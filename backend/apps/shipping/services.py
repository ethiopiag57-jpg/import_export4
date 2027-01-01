from decimal import Decimal
from django.db.models import Sum

from apps.core.models import round_money


def calculate_chargeable_qty(mode: str, actual_weight_kg: Decimal, length_cm=0, width_cm=0, height_cm=0, cbm=Decimal("0"), divisor=Decimal("6000")):
    actual_kg = Decimal(str(actual_weight_kg or 0))
    cbm_val = Decimal(str(cbm or 0))
    if mode == "air":
        if length_cm and width_cm and height_cm:
            vol_kg = (Decimal(str(length_cm)) * Decimal(str(width_cm)) * Decimal(str(height_cm))) / Decimal(str(divisor or 6000))
        else:
            vol_kg = (cbm_val * Decimal("1000000")) / Decimal(str(divisor or 6000))
        chargeable = max(actual_kg, vol_kg)
        return {"mode": mode, "actual_kg": str(round_money(actual_kg)), "volume_kg": str(round_money(vol_kg)), "chargeable_qty": str(round_money(chargeable)), "unit": "kg"}
    if mode == "sea_lcl":
        tonnes = actual_kg / Decimal("1000")
        chargeable = max(cbm_val, tonnes)
        return {"mode": mode, "cbm": str(round_money(cbm_val)), "metric_tonnes": str(round_money(tonnes)), "chargeable_qty": str(round_money(chargeable)), "unit": "W/M"}
    return {"mode": mode, "actual_kg": str(round_money(actual_kg)), "cbm": str(round_money(cbm_val)), "chargeable_qty": "1.00", "unit": "container/trip"}


def calculate_demurrage(containers: int, free_days: int, actual_days: int, rate_per_day: Decimal = None, tiers=None):
    """Calculate demurrage/detention charge per PDF Section 42."""
    chargeable_days = max(int(actual_days) - int(free_days), 0)
    total = Decimal("0.00")
    if chargeable_days > 0:
        if tiers:
            for tier in tiers:
                t_from = int(tier.get("from_day", 1))
                t_to = int(tier.get("to_day", chargeable_days))
                t_rate = Decimal(str(tier.get("rate_per_day", 0)))
                days_in_tier = max(min(chargeable_days, t_to) - t_from + 1, 0)
                total += Decimal(containers) * Decimal(days_in_tier) * t_rate
        else:
            total = Decimal(containers) * Decimal(chargeable_days) * Decimal(str(rate_per_day or 0))
    return {
        "containers": containers,
        "free_days": free_days,
        "actual_days": actual_days,
        "chargeable_days": chargeable_days,
        "total_charge": str(round_money(total)),
    }


def check_document_consistency(invoice):
    """Flag mismatches between LC, Commercial Invoice, and Packing List (PDF E-04)."""
    issues = []
    if invoice.lc_id:
        lc = invoice.lc
        if invoice.grand_total > lc.amount:
            issues.append(f"Invoice total ({invoice.currency} {invoice.grand_total}) exceeds LC amount ({lc.currency} {lc.amount}).")
        if invoice.currency != lc.currency:
            issues.append(f"Invoice currency ({invoice.currency}) does not match LC currency ({lc.currency}).")
        if invoice.invoice_date and lc.expiry_date and invoice.invoice_date > lc.expiry_date:
            issues.append(f"Invoice date ({invoice.invoice_date}) is after LC expiry ({lc.expiry_date}).")

    packing = invoice.shipment.packing_lists.order_by("-created_at").first()
    if packing:
        inv_qty = invoice.lines.aggregate(s=Sum("quantity"))["s"] or Decimal("0")
        pl_qty = sum((Decimal(l.cartons) * l.qty_per_carton for l in packing.lines.all()), Decimal("0"))
        if pl_qty > 0 and inv_qty != pl_qty:
            issues.append(f"Invoice total qty ({inv_qty}) differs from packing list qty ({pl_qty}).")
    else:
        issues.append("No packing list attached to this shipment yet.")

    return {"consistent": len(issues) == 0, "issues": issues}
