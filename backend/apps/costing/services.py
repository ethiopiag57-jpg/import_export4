from decimal import Decimal
from apps.core.exceptions import BusinessRuleError
from apps.core.models import round_money


def _allocate_by_weights(total: Decimal, weights: list[Decimal]) -> list[Decimal]:
    """Allocate `total` proportionally and put any rounding remainder on the largest line so sum == total."""
    total = round_money(total)
    weight_sum = sum(weights, Decimal("0"))
    if weight_sum <= 0:
        raise BusinessRuleError("Allocation basis sum must be greater than zero.")
    shares = [round_money(total * w / weight_sum) for w in weights]
    diff = total - sum(shares, Decimal("0.00"))
    if diff != 0:
        max_idx = max(range(len(weights)), key=lambda i: weights[i])
        shares[max_idx] = round_money(shares[max_idx] + diff)
    return shares


def calculate_landed_cost(items: list[dict], charges: list[dict], exchange_rate=Decimal("1")):
    """
    Reconciled landed cost allocation (PDF Section 30 & 44).
    Each item: {name, qty, unit_price_fx, weight_kg, cbm, duty_rate_pct (optional)}
    Each charge: {name, amount, currency_is_local (bool), method ('value'|'weight'|'cbm'|'equal'), recoverable (bool)}
    """
    rate = Decimal(str(exchange_rate or 1))
    if not items:
        raise BusinessRuleError("Provide at least one item.")
    goods_local = []
    weights = []
    cbms = []
    qtys = []
    for it in items:
        qty = Decimal(str(it["qty"]))
        if qty <= 0:
            raise BusinessRuleError("Item quantity must be positive.")
        qtys.append(qty)
        goods_local.append(round_money(qty * Decimal(str(it["unit_price_fx"])) * rate))
        weights.append(Decimal(str(it.get("weight_kg", 0))))
        cbms.append(Decimal(str(it.get("cbm", 0))))

    allocated = [Decimal("0.00") for _ in items]
    tax_credits = Decimal("0.00")
    expenses = Decimal("0.00")
    charge_breakdown = []

    for ch in charges:
        raw_amt = Decimal(str(ch["amount"]))
        is_local = bool(ch.get("currency_is_local", False))
        amt_local = round_money(raw_amt if is_local else raw_amt * rate)
        if ch.get("recoverable", False):
            tax_credits += amt_local
            charge_breakdown.append({"name": ch["name"], "amount_local": str(amt_local), "treatment": "tax_credit"})
            continue
        method = ch.get("method", "value")
        if method == "none":
            expenses += amt_local
            charge_breakdown.append({"name": ch["name"], "amount_local": str(amt_local), "treatment": "expense"})
            continue
        basis = goods_local if method == "value" else (weights if method == "weight" else (cbms if method == "cbm" else [Decimal("1")] * len(items)))
        shares = _allocate_by_weights(amt_local, basis)
        for i, s in enumerate(shares):
            allocated[i] += s
        charge_breakdown.append({"name": ch["name"], "amount_local": str(amt_local), "method": method, "shares": [str(s) for s in shares]})

    item_results = []
    total_landed = Decimal("0.00")
    for i, it in enumerate(items):
        landed = round_money(goods_local[i] + allocated[i])
        total_landed += landed
        unit_cost = round_money(landed / qtys[i])
        item_results.append({
            "name": it["name"],
            "qty": str(qtys[i]),
            "goods_local": str(goods_local[i]),
            "allocated_charges": str(round_money(allocated[i])),
            "landed_cost": str(landed),
            "cost_per_unit": str(unit_cost),
        })

    return {
        "exchange_rate": str(rate),
        "items": item_results,
        "charges": charge_breakdown,
        "total_landed_cost": str(round_money(total_landed)),
        "total_tax_credits": str(round_money(tax_credits)),
        "total_expenses": str(round_money(expenses)),
    }
