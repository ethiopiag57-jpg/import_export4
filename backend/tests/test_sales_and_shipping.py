from decimal import Decimal
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.documents.services import next_number


@pytest.mark.django_db
def test_full_export_flow_and_snapshots(client_a, buyer_a, product_a):
    # 1. Create quotation
    r_qt = client_a.post("/api/v1/quotations", {
        "buyer": str(buyer_a.id),
        "date": "2027-01-01",
        "currency": "USD",
        "incoterm": "FOB",
        "freight": "200.00",
        "discount": "50.00",
        "lines": [{"product": str(product_a.id), "quantity": "100", "unit_price": "10.00"}],
    }, format="json")
    assert r_qt.status_code == 201
    assert r_qt.data["subtotal"] == "1000.00"
    assert r_qt.data["grand_total"] == "1150.00"
    qt_id = r_qt.data["id"]

    # 2. Submit -> reject requires reason -> approve
    assert client_a.post(f"/api/v1/quotations/{qt_id}/submit").status_code == 200
    assert client_a.post(f"/api/v1/quotations/{qt_id}/reject", {}, format="json").status_code == 400
    assert client_a.post(f"/api/v1/quotations/{qt_id}/approve").status_code == 200

    # 3. Approved doc cannot be edited directly or deleted
    assert client_a.patch(f"/api/v1/quotations/{qt_id}", {"notes": "hack"}, format="json").status_code == 400
    assert client_a.delete(f"/api/v1/quotations/{qt_id}").status_code == 400

    # 4. Convert to proforma -> approve -> convert to sales order
    r_pi = client_a.post(f"/api/v1/quotations/{qt_id}/convert")
    assert r_pi.status_code == 201
    pi_id = r_pi.data["id"]
    assert client_a.post(f"/api/v1/proformas/{pi_id}/submit").status_code == 200
    assert client_a.post(f"/api/v1/proformas/{pi_id}/approve").status_code == 200
    r_so = client_a.post(f"/api/v1/proformas/{pi_id}/convert")
    assert r_so.status_code == 201
    so_id = r_so.data["id"]
    ol_id = r_so.data["lines"][0]["id"]

    # 5. Create shipment and invoice exceeding order qty -> refused
    r_shp = client_a.post("/api/v1/shipments", {"direction": "export", "sales_order": so_id, "mode": "sea_fcl"}, format="json")
    assert r_shp.status_code == 201
    shp_id = r_shp.data["id"]

    r_over = client_a.post("/api/v1/commercial-invoices", {
        "shipment": shp_id,
        "buyer": str(buyer_a.id),
        "invoice_date": "2027-01-05",
        "currency": "USD",
        "lines": [{"order_line": ol_id, "product": str(product_a.id), "quantity": "150", "unit_price": "10.00"}],
    }, format="json")
    assert r_over.status_code == 400

    # 6. Valid invoice within order qty -> issue -> master data edit does NOT alter invoice snapshot
    r_ci = client_a.post("/api/v1/commercial-invoices", {
        "shipment": shp_id,
        "buyer": str(buyer_a.id),
        "invoice_date": "2027-01-05",
        "currency": "USD",
        "lines": [{"order_line": ol_id, "product": str(product_a.id), "quantity": "100", "unit_price": "10.00"}],
    }, format="json")
    assert r_ci.status_code == 201
    ci_id = r_ci.data["id"]
    assert client_a.post(f"/api/v1/commercial-invoices/{ci_id}/issue").status_code == 200

    # Edit product name & HS code
    client_a.patch(f"/api/v1/products/{product_a.id}", {"name": "RENAMED", "hs_code": "999999"}, format="json")
    ci_after = client_a.get(f"/api/v1/commercial-invoices/{ci_id}")
    assert ci_after.data["lines"][0]["name_snapshot"] == "Coffee A1"
    assert ci_after.data["lines"][0]["hs_code_snapshot"] == "090111"


@pytest.mark.django_db
def test_svg_upload_rejected(client_a, buyer_a):
    svg = SimpleUploadedFile("evil.svg", b"<svg xmlns='http://www.w3.org/2000/svg'></svg>", content_type="image/svg+xml")
    res = client_a.post("/api/v1/attachments", {"file": svg, "object_type": "partner", "object_id": str(buyer_a.id)})
    assert res.status_code == 400


@pytest.mark.django_db
def test_quotation_revision_keeps_old_read_only(client_a, buyer_a, product_a):
    r = client_a.post("/api/v1/quotations", {
        "buyer": str(buyer_a.id), "date": "2027-01-01", "currency": "USD", "incoterm": "FOB",
        "lines": [{"product": str(product_a.id), "quantity": "5", "unit_price": "10.00"}],
    }, format="json")
    qt_id = r.data["id"]
    client_a.post(f"/api/v1/quotations/{qt_id}/submit")
    client_a.post(f"/api/v1/quotations/{qt_id}/approve")
    r_rev = client_a.post(f"/api/v1/quotations/{qt_id}/revise")
    assert r_rev.status_code == 201
    assert r_rev.data["revision"] == 2
    assert r_rev.data["number"] == r.data["number"]
    old = client_a.get(f"/api/v1/quotations/{qt_id}")
    assert old.data["status"] == "revised"


@pytest.mark.django_db
def test_sequential_numbering_unique(company_a):
    nums = [next_number(company_a, "QT", 2027) for _ in range(5)]
    assert nums == ["QT-2027-00001", "QT-2027-00002", "QT-2027-00003", "QT-2027-00004", "QT-2027-00005"]
