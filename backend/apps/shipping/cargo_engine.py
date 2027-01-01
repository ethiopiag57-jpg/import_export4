import math
from decimal import Decimal, ROUND_HALF_UP

from apps.core.models import round_money
from .models import ContainerSpec

DIM_TO_CM = {
    "cm": Decimal("1"),
    "m": Decimal("100"),
    "mm": Decimal("0.1"),
    "in": Decimal("2.54"),
}

WT_TO_KG = {
    "kg": Decimal("1"),
    "lb": Decimal("0.45359237"),
    "t": Decimal("1000"),
}

DEFAULT_CONTAINERS = [
    {
        "code": "20STD",
        "name": "20ft Standard",
        "internal_length_cm": Decimal("589.80"),
        "internal_width_cm": Decimal("235.20"),
        "internal_height_cm": Decimal("239.30"),
        "door_width_cm": Decimal("234.00"),
        "door_height_cm": Decimal("228.00"),
        "max_payload_kg": Decimal("21700.00"),
        "tare_weight_kg": Decimal("2300.00"),
        "max_gross_weight_kg": Decimal("24000.00"),
        "nominal_cbm": Decimal("33.0000"),
        "usable_cbm": Decimal("28.0000"),
    },
    {
        "code": "40STD",
        "name": "40ft Standard",
        "internal_length_cm": Decimal("1203.20"),
        "internal_width_cm": Decimal("235.20"),
        "internal_height_cm": Decimal("239.30"),
        "door_width_cm": Decimal("234.00"),
        "door_height_cm": Decimal("228.00"),
        "max_payload_kg": Decimal("26700.00"),
        "tare_weight_kg": Decimal("3780.00"),
        "max_gross_weight_kg": Decimal("30480.00"),
        "nominal_cbm": Decimal("67.0000"),
        "usable_cbm": Decimal("58.0000"),
    },
    {
        "code": "40HC",
        "name": "40ft High Cube",
        "internal_length_cm": Decimal("1203.20"),
        "internal_width_cm": Decimal("235.20"),
        "internal_height_cm": Decimal("269.80"),
        "door_width_cm": Decimal("234.00"),
        "door_height_cm": Decimal("258.50"),
        "max_payload_kg": Decimal("26500.00"),
        "tare_weight_kg": Decimal("3980.00"),
        "max_gross_weight_kg": Decimal("30480.00"),
        "nominal_cbm": Decimal("76.0000"),
        "usable_cbm": Decimal("68.0000"),
    },
    {
        "code": "45HC",
        "name": "45ft High Cube",
        "internal_length_cm": Decimal("1355.60"),
        "internal_width_cm": Decimal("235.20"),
        "internal_height_cm": Decimal("269.80"),
        "door_width_cm": Decimal("234.00"),
        "door_height_cm": Decimal("258.50"),
        "max_payload_kg": Decimal("25600.00"),
        "tare_weight_kg": Decimal("4800.00"),
        "max_gross_weight_kg": Decimal("30400.00"),
        "nominal_cbm": Decimal("86.0000"),
        "usable_cbm": Decimal("76.0000"),
    },
]


def _d(val, default="0") -> Decimal:
    return Decimal(str(val if val not in (None, "") else default))


def calculate_cbm_and_weights(
    length,
    width,
    height,
    dimension_unit="cm",
    quantity=1,
    net_weight=0,
    gross_weight=0,
    weight_unit="kg",
):
    """Exact Decimal CBM (cubic metres) and weight (kg) calculator."""
    cm_factor = DIM_TO_CM.get(dimension_unit, Decimal("1"))
    kg_factor = WT_TO_KG.get(weight_unit, Decimal("1"))
    qty = Decimal(str(int(quantity or 1)))

    l_cm = _d(length) * cm_factor
    w_cm = _d(width) * cm_factor
    h_cm = _d(height) * cm_factor
    unit_cbm = (l_cm * w_cm * h_cm) / Decimal("1000000")
    total_cbm = (unit_cbm * qty).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)

    total_net_kg = (_d(net_weight) * kg_factor * qty).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    total_gross_kg = (_d(gross_weight) * kg_factor * qty).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)

    return {
        "length_cm": l_cm.quantize(Decimal("0.01")),
        "width_cm": w_cm.quantize(Decimal("0.01")),
        "height_cm": h_cm.quantize(Decimal("0.01")),
        "unit_cbm": unit_cbm.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP),
        "total_cbm": total_cbm,
        "total_net_kg": total_net_kg,
        "total_gross_kg": total_gross_kg,
    }


def _ceil_div(num: Decimal, den: Decimal) -> int:
    if den <= 0 or num <= 0:
        return 0
    return int(math.ceil(num / den))


def estimate_containers(total_cbm, total_gross_kg, spec: dict, packages=None):
    """
    Estimate container count from BOTH volume and weight:
      Nv = ceil(total_cbm / usable_cbm)
      Nw = ceil(total_gross_kg / max_payload_kg)
      N  = max(Nv, Nw)
    Also returns physical loading warnings (never guarantees physical fit).
    """
    cbm = _d(total_cbm)
    gross_kg = _d(total_gross_kg)
    usable_cbm = _d(spec.get("usable_cbm"), "1")
    max_payload = _d(spec.get("max_payload_kg"), "1")
    door_w = _d(spec.get("door_width_cm"))
    door_h = _d(spec.get("door_height_cm"))
    int_l = _d(spec.get("internal_length_cm"))
    int_w = _d(spec.get("internal_width_cm"))
    int_h = _d(spec.get("internal_height_cm"))

    n_vol = _ceil_div(cbm, usable_cbm)
    n_wt = _ceil_div(gross_kg, max_payload)
    required = max(n_vol, n_wt, 1 if (cbm > 0 or gross_kg > 0) else 0)

    total_cap_cbm = usable_cbm * required
    total_cap_kg = max_payload * required
    vol_util_pct = (cbm / total_cap_cbm * Decimal("100")).quantize(Decimal("0.01")) if total_cap_cbm > 0 else Decimal("0.00")
    wt_util_pct = (gross_kg / total_cap_kg * Decimal("100")).quantize(Decimal("0.01")) if total_cap_kg > 0 else Decimal("0.00")

    warnings = []
    if n_wt > n_vol and required > 1:
        warnings.append("Weight-limited shipment: cargo reaches payload limit before volume limit.")
    if gross_kg > max_payload and required == 1:
        warnings.append("Container overloaded by weight.")
    if cbm > usable_cbm and required == 1:
        warnings.append("Insufficient usable volume in a single container.")

    for pkg in (packages or []):
        l_cm = _d(pkg.get("length_cm"))
        w_cm = _d(pkg.get("width_cm"))
        h_cm = _d(pkg.get("height_cm"))
        label = pkg.get("package_code") or pkg.get("description") or "Package"
        if door_h > 0 and h_cm > door_h:
            warnings.append(f"{label}: height ({h_cm} cm) exceeds door height ({door_h} cm).")
        if door_w > 0 and w_cm > door_w and not pkg.get("rotatable", True):
            warnings.append(f"{label}: non-rotatable width ({w_cm} cm) exceeds door width ({door_w} cm).")
        if int_l > 0 and max(l_cm, w_cm, h_cm) > int_l:
            warnings.append(f"{label}: exceeds container internal length ({int_l} cm).")
        if not pkg.get("stackable", True):
            warnings.append(f"{label}: marked non-stackable; verify floor space manually.")
        if pkg.get("hazardous_class"):
            warnings.append(f"{label}: hazardous cargo (class {pkg['hazardous_class']}); verify segregation rules.")
        if pkg.get("fragile"):
            warnings.append(f"{label}: fragile cargo; verify dunnage and weight distribution.")

    return {
        "containers_by_volume": n_vol,
        "containers_by_weight": n_wt,
        "estimated_containers": required,
        "total_cbm": str(cbm),
        "total_gross_kg": str(gross_kg),
        "remaining_usable_cbm": str((total_cap_cbm - cbm).quantize(Decimal("0.01"))),
        "remaining_payload_kg": str((total_cap_kg - gross_kg).quantize(Decimal("0.01"))),
        "volume_utilization_pct": str(vol_util_pct),
        "weight_utilization_pct": str(wt_util_pct),
        "warnings": warnings,
        "note": "Planning estimate only. Confirm physical loading plan with carrier/warehouse.",
    }


def allocate_cargo_cost(total_cost, items: list, method: str = "cbm"):
    """
    Distribute total_cost across items by cbm, weight, quantity, value, or equal.
    Rounding differences are reconciled onto the largest line so the sum equals total_cost exactly.
    """
    total = round_money(total_cost)
    if not items:
        return {"total_cost": str(total), "method": method, "allocations": []}

    weights = []
    for item in items:
        if method == "equal":
            weights.append(Decimal("1"))
        else:
            weights.append(max(Decimal("0"), _d(item.get(method, 0))))

    weight_sum = sum(weights, Decimal("0"))
    if weight_sum <= 0:
        weights = [Decimal("1") for _ in items]
        weight_sum = Decimal(len(items))

    allocations = []
    running = Decimal("0.00")
    largest_idx = 0
    for idx, (item, w) in enumerate(zip(items, weights)):
        share = (w / weight_sum)
        amt = round_money(total * share)
        running += amt
        if w > weights[largest_idx]:
            largest_idx = idx
        allocations.append({
            "key": item.get("key") or str(idx + 1),
            "basis_value": str(w),
            "share_pct": str((share * Decimal("100")).quantize(Decimal("0.01"))),
            "allocated_cost": amt,
        })

    diff = round_money(total - running)
    if diff != 0:
        allocations[largest_idx]["allocated_cost"] = round_money(allocations[largest_idx]["allocated_cost"] + diff)

    return {
        "total_cost": str(total),
        "method": method,
        "allocations": [
            {**a, "allocated_cost": str(a["allocated_cost"])}
            for a in allocations
        ],
    }


def seed_default_containers(company, user=None):
    created = 0
    for spec in DEFAULT_CONTAINERS:
        _, was_created = ContainerSpec.objects.get_or_create(
            company=company,
            code=spec["code"],
            defaults={**spec, "created_by": user},
        )
        if was_created:
            created += 1
    return created
