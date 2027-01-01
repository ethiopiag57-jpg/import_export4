from decimal import Decimal
import pytest

from apps.shipping.cargo_engine import (
    allocate_cargo_cost,
    calculate_cbm_and_weights,
    estimate_containers,
)


def test_cbm_calculation_spec_example():
    # 100 cartons, 60 x 40 x 50 cm = 12.000000 CBM
    res = calculate_cbm_and_weights(
        length=60, width=40, height=50, dimension_unit="cm", quantity=100,
        net_weight=10, gross_weight=11, weight_unit="kg",
    )
    assert res["total_cbm"] == Decimal("12.000000")
    assert res["total_net_kg"] == Decimal("1000.0000")
    assert res["total_gross_kg"] == Decimal("1100.0000")


def test_container_estimation_spec_example_and_warnings():
    spec = {
        "usable_cbm": "60",
        "max_payload_kg": "25000",
        "door_width_cm": "234",
        "door_height_cm": "258",
        "internal_length_cm": "1203",
    }
    res = estimate_containers(
        total_cbm=120,
        total_gross_kg=35000,
        spec=spec,
        packages=[
            {"package_code": "CRATE-1", "length_cm": "200", "width_cm": "250", "height_cm": "270", "rotatable": False, "stackable": False}
        ],
    )
    assert res["containers_by_volume"] == 2
    assert res["containers_by_weight"] == 2
    assert res["estimated_containers"] == 2
    assert any("door height" in w for w in res["warnings"])
    assert any("non-stackable" in w for w in res["warnings"])


def test_cargo_cost_allocation_spec_example():
    # Total freight $2,000, item A occupies 25% volume -> $500.00
    res = allocate_cargo_cost(
        total_cost="2000.00",
        items=[
            {"key": "A", "cbm": "25"},
            {"key": "B", "cbm": "75"},
        ],
        method="cbm",
    )
    assert res["allocations"][0]["allocated_cost"] == "500.00"
    assert res["allocations"][1]["allocated_cost"] == "1500.00"


@pytest.mark.django_db
def test_cargo_api_endpoints(client_a):
    seed = client_a.post("/api/v1/container-specs/seed-defaults")
    assert seed.status_code == 200
    assert seed.data["created"] == 4

    pkg = client_a.post("/api/v1/cargo-packages", {
        "package_code": "CTN-100",
        "quantity": 100,
        "length": "60",
        "width": "40",
        "height": "50",
        "dimension_unit": "cm",
        "net_weight": "10",
        "gross_weight": "11",
    }, format="json")
    assert pkg.status_code == 201
    assert Decimal(pkg.data["calculated_cbm"]) == Decimal("12.000000")

    calc = client_a.post("/api/v1/cargo/calculate-cbm", {
        "length": 60, "width": 40, "height": 50, "dimension_unit": "cm", "quantity": 100,
    }, format="json")
    assert calc.status_code == 200
    assert Decimal(calc.data["total_cbm"]) == Decimal("12.000000")
