from decimal import Decimal
import pytest

from apps.sales.models import Quotation, SalesOrder


@pytest.mark.django_db
def test_buyer_inquiry_convert_fulfillment_and_export_dashboard(client_a, client_b, buyer_a, product_a, warehouse_a):
    # 1. Create Buyer Inquiry
    inq = client_a.post("/api/v1/buyer-inquiries", {
        "buyer": str(buyer_a.id),
        "product": str(product_a.id),
        "quantity": "500",
        "target_price": "6.50",
        "currency": "USD",
        "delivery_destination": "Hamburg, DE",
    }, format="json")
    assert inq.status_code == 201
    inq_id = inq.data["id"]

    # Cross-company isolation
    assert client_b.get(f"/api/v1/buyer-inquiries/{inq_id}").status_code == 404

    # 2. Convert Inquiry -> Quotation
    conv = client_a.post(f"/api/v1/buyer-inquiries/{inq_id}/convert-to-quotation", {"incoterm": "CIF"}, format="json")
    assert conv.status_code == 201
    qt = Quotation.objects.get(pk=conv.data["quotation_id"])
    assert qt.grand_total == Decimal("3250.00")

    # Cannot convert twice
    assert client_a.post(f"/api/v1/buyer-inquiries/{inq_id}/convert-to-quotation").status_code == 400

    # 3. Create Sales Order -> Reserve Stock -> Update Fulfillment
    so = client_a.post("/api/v1/sales-orders", {
        "buyer": str(buyer_a.id),
        "date": "2027-01-10",
        "currency": "USD",
        "incoterm": "FOB",
        "lines": [{"product": str(product_a.id), "quantity": "100", "unit_price": "7.00"}],
    }, format="json")
    assert so.status_code == 201
    so_id = so.data["id"]

    resv = client_a.post(f"/api/v1/sales-orders/{so_id}/reserve-stock", {"warehouse": str(warehouse_a.id)}, format="json")
    assert resv.status_code == 200
    assert resv.data["fulfillment_status"] == "stock_reserved"
    assert resv.data["reservations_created"] == 1

    upd = client_a.post(f"/api/v1/sales-orders/{so_id}/update-fulfillment", {"fulfillment_status": "shipment_ready"}, format="json")
    assert upd.status_code == 200
    assert upd.data["fulfillment_status"] == "shipment_ready"

    # 4. Export Dashboard reflects live DB
    dash = client_a.get("/api/v1/exports/dashboard")
    assert dash.status_code == 200
    assert dash.data["buyer_inquiries"] == 1
    assert dash.data["orders_ready_for_shipment"] == 1
