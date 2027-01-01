import pytest

from apps.partners.models import Partner


@pytest.mark.django_db
def test_partner_verification_disputes_and_comms(client_a, client_b, company_a):
    sup = Partner.objects.create(
        company=company_a,
        partner_type="supplier",
        name="Global Beans Supplier",
        country="ET",
        registration_no="SUP-REG-1",
        preferred_currency="USD",
        payment_terms="LC at sight",
    )

    # Verify supplier
    v = client_a.post(f"/api/v1/partners/{sup.id}/verify", {"status": "verified"}, format="json")
    assert v.status_code == 200
    assert v.data["verification_status"] == "verified"

    # Record dispute
    d = client_a.post(f"/api/v1/partners/{sup.id}/disputes", {
        "subject": "Short shipment",
        "description": "Missing 2 cartons on GRN-1",
        "severity": "high",
    }, format="json")
    assert d.status_code == 201
    assert len(client_a.get(f"/api/v1/partners/{sup.id}/disputes").data) == 1

    # Record communication
    c = client_a.post(f"/api/v1/partners/{sup.id}/communications", {
        "channel": "email",
        "subject": "Follow-up on replacement",
        "summary": "Supplier agreed to credit next invoice.",
    }, format="json")
    assert c.status_code == 201

    # Cross-company isolation
    assert client_b.get(f"/api/v1/partners/{sup.id}/disputes").status_code == 404


@pytest.mark.django_db
def test_hs_code_verification_and_history(client_a, client_b):
    r = client_a.post("/api/v1/hs-codes", {
        "code": "090111",
        "country_code": "ET",
        "description": "Coffee, not roasted, not decaffeinated",
        "ai_suggested": True,
        "permit_requirements": "ECX Export Permit",
    }, format="json")
    assert r.status_code == 201
    assert r.data["verified"] is False
    assert r.data["chapter"] == "09"
    assert r.data["heading"] == "0901"

    hs_id = r.data["id"]
    assert client_b.get(f"/api/v1/hs-codes/{hs_id}").status_code == 404

    v = client_a.post(f"/api/v1/hs-codes/{hs_id}/verify", format="json")
    assert v.status_code == 200
    assert v.data["verified"] is True
    assert len(v.data["history"]) == 2


@pytest.mark.django_db
def test_procurement_flow_pr_rfq_offer_compare_po_revise(client_a, company_a, product_a):
    sup1 = Partner.objects.create(company=company_a, partner_type="supplier", name="Supplier 1", country="CN")
    sup2 = Partner.objects.create(company=company_a, partner_type="supplier", name="Supplier 2", country="IN")

    # 1. Purchase Request -> submit -> approve
    pr = client_a.post("/api/v1/purchase-requests", {
        "needed_by": "2027-02-01",
        "justification": "Q1 replenishment",
        "lines": [{"product": str(product_a.id), "quantity": "100", "estimated_unit_price": "4.00"}],
    }, format="json")
    assert pr.status_code == 201
    pr_id = pr.data["id"]
    assert client_a.post(f"/api/v1/purchase-requests/{pr_id}/submit").status_code == 200
    assert client_a.post(f"/api/v1/purchase-requests/{pr_id}/approve").status_code == 200

    # 2. Issue RFQ
    rfq = client_a.post("/api/v1/rfqs", {
        "purchase_request": pr_id,
        "suppliers": [str(sup1.id), str(sup2.id)],
        "issue_date": "2027-01-05",
        "currency": "USD",
        "incoterm": "FOB",
        "lines": [{"product": str(product_a.id), "quantity": "100"}],
    }, format="json")
    assert rfq.status_code == 201
    rfq_id = rfq.data["id"]
    assert client_a.post(f"/api/v1/rfqs/{rfq_id}/issue").status_code == 200

    # 3. Two supplier offers -> compare -> select lowest -> convert to PO
    o1 = client_a.post("/api/v1/supplier-offers", {
        "rfq": rfq_id, "supplier": str(sup1.id), "date": "2027-01-06", "currency": "USD",
        "lead_time_days": 20, "lines": [{"product": str(product_a.id), "quantity": "100", "unit_price": "4.50"}],
    }, format="json")
    o2 = client_a.post("/api/v1/supplier-offers", {
        "rfq": rfq_id, "supplier": str(sup2.id), "date": "2027-01-06", "currency": "USD",
        "lead_time_days": 25, "lines": [{"product": str(product_a.id), "quantity": "100", "unit_price": "3.90"}],
    }, format="json")
    assert o1.status_code == 201 and o2.status_code == 201

    comp = client_a.get(f"/api/v1/supplier-offers/compare?rfq={rfq_id}")
    assert comp.status_code == 200
    assert comp.data[0]["is_lowest"] is True
    assert comp.data[0]["supplier"] == "Supplier 2"

    po_res = client_a.post(f"/api/v1/supplier-offers/{o2.data['id']}/convert-to-po", {"delivery_destination": "Modjo Dry Port"}, format="json")
    assert po_res.status_code == 201
    po_id = po_res.data["id"]

    # 4. Submit -> Approve -> Revise (preserves history instead of overwriting)
    assert client_a.post(f"/api/v1/purchase-orders/{po_id}/submit").status_code == 200
    assert client_a.post(f"/api/v1/purchase-orders/{po_id}/approve").status_code == 200
    rev = client_a.post(f"/api/v1/purchase-orders/{po_id}/revise", {"notes": "Adjusted delivery"}, format="json")
    assert rev.status_code == 201
    assert rev.data["revision"] == 2
    assert str(rev.data["parent"]) == str(po_id)
