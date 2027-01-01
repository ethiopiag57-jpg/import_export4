from decimal import Decimal
import pytest

from apps.partners.models import Partner
from apps.shipping.models import CostCode, Shipment, ShipmentCharge


@pytest.mark.django_db
def test_freight_rfq_compare_select_and_isolation(client_a, client_b, company_a):
    p1 = Partner.objects.create(company=company_a, partner_type="shipper", name="Provider A", country="CN")
    p2 = Partner.objects.create(company=company_a, partner_type="shipper", name="Provider B", country="DE")

    rfq = client_a.post("/api/v1/freight-rfqs", {
        "mode": "sea_fcl", "origin": "Shanghai", "destination": "Djibouti", "container_type": "40HC",
    }, format="json")
    assert rfq.status_code == 201
    rfq_id = rfq.data["id"]

    q1 = client_a.post("/api/v1/freight-quotations", {
        "rfq": rfq_id, "provider": str(p1.id),
        "base_freight": "2500.00", "handling_charges": "200.00",
        "transit_days": 25, "free_days": 7, "currency": "USD",
    }, format="json")
    q2 = client_a.post("/api/v1/freight-quotations", {
        "rfq": rfq_id, "provider": str(p2.id),
        "base_freight": "2800.00", "handling_charges": "150.00",
        "transit_days": 21, "free_days": 10, "currency": "USD",
    }, format="json")
    assert q1.status_code == 201 and q2.status_code == 201
    assert Decimal(q1.data["total_amount"]) == Decimal("2700.00")
    assert Decimal(q2.data["total_amount"]) == Decimal("2950.00")

    comp = client_a.get(f"/api/v1/freight-quotations/compare?rfq={rfq_id}")
    assert comp.status_code == 200
    assert comp.data[0]["is_lowest_cost"] is True
    assert comp.data[1]["is_shortest_transit"] is True
    assert comp.data[1]["is_longest_free_time"] is True

    # Reason is mandatory (never auto-select)
    assert client_a.post(f"/api/v1/freight-quotations/{q2.data['id']}/select", {"reason": ""}, format="json").status_code == 400
    sel = client_a.post(f"/api/v1/freight-quotations/{q2.data['id']}/select", {"reason": "Faster transit & more free days"}, format="json")
    assert sel.status_code == 200
    assert sel.data["selected"] is True

    # Cross-company isolation
    assert client_b.get(f"/api/v1/freight-rfqs/{rfq_id}").status_code == 404


@pytest.mark.django_db
def test_shipment_cost_variance(client_a, company_a):
    shp = Shipment.objects.create(company=company_a, number="SHP-VAR-1", direction="import", mode="sea_fcl")
    cc = CostCode.objects.create(company=company_a, code="FRT", name="Freight", group="main_freight")
    ShipmentCharge.objects.create(company=company_a, shipment=shp, cost_code=cc, description="Ocean", estimated_amount=Decimal("2500.00"), actual_amount=Decimal("2650.00"))
    ShipmentCharge.objects.create(company=company_a, shipment=shp, cost_code=cc, description="Handling", estimated_amount=Decimal("200.00"), actual_amount=Decimal("250.00"))
    ShipmentCharge.objects.create(company=company_a, shipment=shp, cost_code=cc, description="Insurance", estimated_amount=Decimal("100.00"), actual_amount=Decimal("100.00"))

    res = client_a.get(f"/api/v1/shipments/{shp.id}/cost-variance")
    assert res.status_code == 200
    assert Decimal(res.data["estimated_cost"]) == Decimal("2800.00")
    assert Decimal(res.data["actual_cost"]) == Decimal("3000.00")
    assert Decimal(res.data["variance"]) == Decimal("200.00")
    assert Decimal(res.data["variance_pct"]) == Decimal("7.14")
