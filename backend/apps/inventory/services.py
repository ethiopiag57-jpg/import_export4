from datetime import date
from decimal import Decimal
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.audit.services import log_action
from apps.core.exceptions import BusinessRuleError
from apps.core.models import round_money, round_qty
from .models import Lot, StockCount, StockMove, StockReservation, TaxRule

ON_HAND_TYPES = {
    StockMove.MoveType.GOODS_RECEIPT,
    StockMove.MoveType.ISSUE,
    StockMove.MoveType.TRANSFER_OUT,
    StockMove.MoveType.TRANSFER_IN,
    StockMove.MoveType.RETURN,
    StockMove.MoveType.DAMAGE,
    StockMove.MoveType.ADJUSTMENT,
}


def get_bulk_stock_balances(company, products, warehouse=None) -> dict:
    """Compute stock balances for many products in 3 aggregated queries (zero N+1)."""
    product_ids = [p.id for p in products]
    if not product_ids:
        return {}

    move_qs = StockMove.objects.filter(company=company, product_id__in=product_ids)
    if warehouse is not None:
        move_qs = move_qs.filter(warehouse=warehouse)

    move_aggs = move_qs.values("product_id", "move_type").annotate(
        qty=Sum("qty_delta"),
        val=Sum("total_value"),
    )

    res_qs = StockReservation.objects.filter(company=company, product_id__in=product_ids, is_active=True)
    if warehouse is not None:
        res_qs = res_qs.filter(warehouse=warehouse)
    res_map = {
        r["product_id"]: (r["qty"] or Decimal("0"))
        for r in res_qs.values("product_id").annotate(qty=Sum("quantity"))
    }

    by_prod = {}
    for row in move_aggs:
        pid = row["product_id"]
        bucket = by_prod.setdefault(pid, {
            "on_hand": Decimal("0"),
            "on_hold": Decimal("0"),
            "hold_rel": Decimal("0"),
            "in_qty": Decimal("0"),
            "in_val": Decimal("0"),
        })
        mtype = row["move_type"]
        q = row["qty"] or Decimal("0")
        v = row["val"] or Decimal("0")
        if mtype in ON_HAND_TYPES:
            bucket["on_hand"] += q
        if mtype == StockMove.MoveType.QUALITY_HOLD:
            bucket["on_hold"] += q
        elif mtype == StockMove.MoveType.HOLD_RELEASE:
            bucket["hold_rel"] += q
        if mtype in {StockMove.MoveType.GOODS_RECEIPT, StockMove.MoveType.TRANSFER_IN, StockMove.MoveType.RETURN} and q > 0:
            bucket["in_qty"] += q
            bucket["in_val"] += v

    result = {}
    for p in products:
        b = by_prod.get(p.id, {})
        on_hand = b.get("on_hand", Decimal("0"))
        net_hold = max(b.get("on_hold", Decimal("0")) - abs(b.get("hold_rel", Decimal("0"))), Decimal("0"))
        reserved = res_map.get(p.id, Decimal("0"))
        available = on_hand - reserved - net_hold
        in_qty = b.get("in_qty", Decimal("0"))
        in_val = b.get("in_val", Decimal("0"))
        avg_cost = (in_val / in_qty) if in_qty > 0 else p.cost
        result[p.id] = {
            "on_hand": round_qty(on_hand),
            "reserved": round_qty(reserved),
            "on_hold": round_qty(net_hold),
            "available": round_qty(available),
            "weighted_avg_cost": round_money(avg_cost),
            "stock_value": round_money(max(on_hand, Decimal("0")) * avg_cost),
        }
    return result


def get_stock_balance(company, product, warehouse=None):
    qs = StockMove.objects.filter(company=company, product=product)
    if warehouse is not None:
        qs = qs.filter(warehouse=warehouse)
    on_hand = qs.filter(move_type__in=ON_HAND_TYPES).aggregate(s=Sum("qty_delta"))["s"] or Decimal("0")
    on_hold = qs.filter(move_type=StockMove.MoveType.QUALITY_HOLD).aggregate(s=Sum("qty_delta"))["s"] or Decimal("0")
    hold_rel = qs.filter(move_type=StockMove.MoveType.HOLD_RELEASE).aggregate(s=Sum("qty_delta"))["s"] or Decimal("0")
    net_hold = max(on_hold - abs(hold_rel), Decimal("0"))
    res_qs = StockReservation.objects.filter(company=company, product=product, is_active=True)
    if warehouse is not None:
        res_qs = res_qs.filter(warehouse=warehouse)
    reserved = res_qs.aggregate(s=Sum("quantity"))["s"] or Decimal("0")
    available = on_hand - reserved - net_hold
    # Weighted average cost from receipts & positive adjustments
    in_moves = qs.filter(
        move_type__in={StockMove.MoveType.GOODS_RECEIPT, StockMove.MoveType.TRANSFER_IN, StockMove.MoveType.RETURN},
        qty_delta__gt=0,
    )
    in_qty = in_moves.aggregate(s=Sum("qty_delta"))["s"] or Decimal("0")
    in_val = in_moves.aggregate(s=Sum("total_value"))["s"] or Decimal("0")
    avg_cost = (in_val / in_qty) if in_qty > 0 else product.cost
    return {
        "on_hand": round_qty(on_hand),
        "reserved": round_qty(reserved),
        "on_hold": round_qty(net_hold),
        "available": round_qty(available),
        "weighted_avg_cost": round_money(avg_cost),
        "stock_value": round_money(max(on_hand, Decimal("0")) * avg_cost),
    }


@transaction.atomic
def record_stock_move(
    company,
    user,
    product,
    warehouse,
    move_type: str,
    qty_delta: Decimal,
    unit_cost: Decimal = None,
    lot: Lot = None,
    reference_type: str = "",
    reference_id: str = "",
    reason: str = "",
    move_date: date = None,
):
    # Lock the product row to serialize concurrent stock checks
    locked_product = product.__class__.objects.select_for_update().get(pk=product.pk, company=company)
    qty_delta = round_qty(qty_delta)
    if move_type in {
        StockMove.MoveType.ISSUE,
        StockMove.MoveType.TRANSFER_OUT,
        StockMove.MoveType.DAMAGE,
    } and qty_delta > 0:
        qty_delta = -qty_delta

    if move_type in ON_HAND_TYPES and qty_delta < 0:
        bal = get_stock_balance(company, locked_product, warehouse)
        if bal["on_hand"] + qty_delta < 0:
            raise BusinessRuleError(
                f"Insufficient stock for {locked_product.sku} in {warehouse.code}. "
                f"On hand: {bal['on_hand']}, requested change: {qty_delta}."
            )

    if unit_cost is None:
        bal = get_stock_balance(company, locked_product, warehouse)
        unit_cost = bal["weighted_avg_cost"]
    unit_cost = Decimal(str(unit_cost))
    total_value = round_money(qty_delta * unit_cost)
    move = StockMove.objects.create(
        company=company,
        created_by=user,
        product=locked_product,
        warehouse=warehouse,
        lot=lot,
        move_type=move_type,
        qty_delta=qty_delta,
        unit_cost=unit_cost,
        total_value=total_value,
        reference_type=reference_type,
        reference_id=str(reference_id),
        reason=reason,
        move_date=move_date or timezone.now().date(),
    )
    log_action(company, user, "stock.move_created", "stock_move", move.id, after={"sku": locked_product.sku, "type": move_type, "qty_delta": str(qty_delta)})
    return move


@transaction.atomic
def post_stock_count(stock_count: StockCount, user):
    if stock_count.status != StockCount.Status.APPROVED:
        raise BusinessRuleError("Only an approved stock count can be posted.")
    created_moves = []
    for line in stock_count.lines.select_related("product", "lot"):
        diff = round_qty(line.counted_qty - line.system_qty)
        if diff == 0:
            continue
        move = record_stock_move(
            company=stock_count.company,
            user=user,
            product=line.product,
            warehouse=stock_count.warehouse,
            lot=line.lot,
            move_type=StockMove.MoveType.ADJUSTMENT,
            qty_delta=diff,
            reference_type="stock_count",
            reference_id=stock_count.id,
            reason=line.reason or f"Stock count {stock_count.number}",
            move_date=stock_count.count_date,
        )
        created_moves.append(move)
    stock_count.status = StockCount.Status.POSTED
    stock_count.save(update_fields=["status"])
    return created_moves


def _pick_tax_rule(company, country_code: str, tax_type: str, hs_code: str, as_of: date):
    qs = (
        TaxRule.objects.filter(
            company=company,
            country_code=country_code.upper(),
            tax_type=tax_type,
            is_active=True,
            start_date__lte=as_of,
        )
        .exclude(end_date__lt=as_of)
    )
    if hs_code:
        specific = [r for r in qs if r.hs_code_prefix and hs_code.startswith(r.hs_code_prefix)]
        if specific:
            specific.sort(key=lambda r: (len(r.hs_code_prefix), r.start_date), reverse=True)
            return specific[0]
    general = qs.filter(hs_code_prefix="").order_by("-start_date").first()
    return general


def calculate_import_tax(
    company,
    cif_value: Decimal,
    country_code: str = "ET",
    hs_code: str = "",
    as_of: date = None,
    duty_rate_override: Decimal = None,
    excise_rate_override: Decimal = None,
    apply_surtax: bool = None,
    override_reason: str = "",
):
    """
    Calculate import taxes strictly from dated TaxRule records in the database.
    Implements cascading bases matching PDF Section 43 (Ethiopia customs survey):
      - duty on CIF
      - excise on CIF + duty
      - surtax on CIF + duty + excise (when applicable; mutually exclusive with social welfare levy)
      - social welfare levy on CIF (when surtax is not applied)
      - VAT on CIF + duty + excise + surtax + social welfare levy
      - withholding tax on CIF (creditable)
    """
    as_of = as_of or timezone.now().date()
    cif = round_money(cif_value)
    if (duty_rate_override is not None or excise_rate_override is not None) and not override_reason.strip():
        raise BusinessRuleError("A reason is required when overriding a dated tax rate.")

    duty_rule = _pick_tax_rule(company, country_code, TaxRule.TaxType.CUSTOMS_DUTY, hs_code, as_of)
    excise_rule = _pick_tax_rule(company, country_code, TaxRule.TaxType.EXCISE, hs_code, as_of)
    surtax_rule = _pick_tax_rule(company, country_code, TaxRule.TaxType.SURTAX, hs_code, as_of)
    swl_rule = _pick_tax_rule(company, country_code, TaxRule.TaxType.SOCIAL_WELFARE, hs_code, as_of)
    vat_rule = _pick_tax_rule(company, country_code, TaxRule.TaxType.VAT, hs_code, as_of)
    wht_rule = _pick_tax_rule(company, country_code, TaxRule.TaxType.WITHHOLDING, hs_code, as_of)

    duty_rate = Decimal(str(duty_rate_override)) if duty_rate_override is not None else (duty_rule.rate_pct if duty_rule else Decimal("0"))
    excise_rate = Decimal(str(excise_rate_override)) if excise_rate_override is not None else (excise_rule.rate_pct if excise_rule else Decimal("0"))

    if apply_surtax is None:
        surtax_applicable = bool(surtax_rule and duty_rate >= Decimal("25"))
    else:
        surtax_applicable = bool(apply_surtax and surtax_rule)

    surtax_rate = surtax_rule.rate_pct if (surtax_rule and surtax_applicable) else Decimal("0")
    swl_rate = swl_rule.rate_pct if (swl_rule and not surtax_applicable) else Decimal("0")
    vat_rate = vat_rule.rate_pct if vat_rule else Decimal("0")
    wht_rate = wht_rule.rate_pct if wht_rule else Decimal("0")

    duty_amt = round_money(cif * duty_rate / Decimal("100"))
    excise_base = cif + duty_amt
    excise_amt = round_money(excise_base * excise_rate / Decimal("100"))
    surtax_base = cif + duty_amt + excise_amt
    surtax_amt = round_money(surtax_base * surtax_rate / Decimal("100"))
    swl_amt = round_money(cif * swl_rate / Decimal("100"))
    vat_base = cif + duty_amt + excise_amt + surtax_amt + swl_amt
    vat_amt = round_money(vat_base * vat_rate / Decimal("100"))
    wht_amt = round_money(cif * wht_rate / Decimal("100"))

    def _entry(label, rate, base, amount, rule, recoverable=False):
        return {
            "tax": label,
            "rate_pct": str(rate),
            "base": str(round_money(base)),
            "amount": str(amount),
            "recoverable": recoverable,
            "source_document": rule.source_document if rule else "No active dated rule configured",
        }

    breakdown = [
        _entry("Customs Duty", duty_rate, cif, duty_amt, duty_rule, False),
        _entry("Excise", excise_rate, excise_base, excise_amt, excise_rule, False),
        _entry("Surtax", surtax_rate, surtax_base, surtax_amt, surtax_rule, False),
        _entry("Social Welfare Levy", swl_rate, cif, swl_amt, swl_rule, False),
        _entry("VAT", vat_rate, vat_base, vat_amt, vat_rule, bool(vat_rule.is_recoverable) if vat_rule else True),
        _entry("Withholding Tax", wht_rate, cif, wht_amt, wht_rule, bool(wht_rule.is_recoverable) if wht_rule else True),
    ]
    non_recoverable = sum(Decimal(item["amount"]) for item in breakdown if not item["recoverable"])
    recoverable = sum(Decimal(item["amount"]) for item in breakdown if item["recoverable"])
    total_payable = non_recoverable + recoverable
    return {
        "country_code": country_code.upper(),
        "as_of": str(as_of),
        "cif_value": str(cif),
        "breakdown": breakdown,
        "non_recoverable_total": str(round_money(non_recoverable)),
        "recoverable_credit_total": str(round_money(recoverable)),
        "total_paid_at_customs": str(round_money(total_payable)),
        "override_reason": override_reason,
    }
