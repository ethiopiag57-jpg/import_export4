from decimal import Decimal
import pytest

from apps.shipping.models import Shipment


@pytest.mark.django_db
def test_air_rail_road_calculators(client_a):
    # Air: 10 boxes 60x40x50 cm / 6000 = 200 kg volumetric > 150 kg gross
    air = client_a.post("/api/v1/logistics/air-chargeable-weight", {
        "length_cm": 60, "width_cm": 40, "height_cm": 50, "quantity": 10,
        "divisor": 6000, "gross_weight_kg": 150, "rate_per_kg": "4.50", "surcharges": "100",
    }, format="json")
    assert air.status_code == 200
    assert Decimal(air.data["volumetric_weight_kg"]) == Decimal("200.00")
    assert Decimal(air.data["chargeable_weight_kg"]) == Decimal("200.00")
    assert Decimal(air.data["estimated_freight"]) == Decimal("1000.00")

    # Rail: 120,000 kg / 50,000 kg = 3 wagons; 140 / 65 = 3 wagons
    rail = client_a.post("/api/v1/logistics/rail-wagon-estimate", {
        "cargo_weight_kg": 120000, "cargo_cbm": 140,
        "wagon_payload_kg": 50000, "wagon_usable_cbm": 65,
    }, format="json")
    assert rail.status_code == 200
    assert rail.data["estimated_wagons"] == 3

    # Road: 850 km * 2.20 + 150 = 2020.00
    road = client_a.post("/api/v1/logistics/road-cost", {
        "distance_km": 850, "rate_per_km": "2.20", "other_charges": "150",
    }, format="json")
    assert road.status_code == 200
    assert Decimal(road.data["total_road_cost"]) == Decimal("2020.00")


@pytest.mark.django_db
def test_multimodal_shipment_legs_and_isolation(client_a, client_b, company_a):
    shp = Shipment.objects.create(company=company_a, number="SHP-MM-1", direction="import", mode="multimodal")
    l1 = client_a.post("/api/v1/shipment-legs", {
        "shipment": str(shp.id), "sequence": 1, "mode": "sea_fcl",
        "origin": "Shanghai", "destination": "Djibouti", "cost": "2800.00", "currency": "USD",
    }, format="json")
    l2 = client_a.post("/api/v1/shipment-legs", {
        "shipment": str(shp.id), "sequence": 2, "mode": "rail",
        "origin": "Djibouti", "destination": "Modjo", "cost": "950.00", "currency": "USD",
    }, format="json")
    assert l1.status_code == 201 and l2.status_code == 201

    ms = client_a.post(f"/api/v1/shipment-legs/{l2.data['id']}/add-milestone", {
        "event": "Departed", "location": "Djibouti Terminal", "status": "in_transit",
    }, format="json")
    assert ms.status_code == 200
    assert ms.data["status"] == "in_transit"
    assert len(ms.data["milestones"]) == 1

    # Cross-company isolation
    assert client_b.get(f"/api/v1/shipment-legs/{l1.data['id']}").status_code == 404
