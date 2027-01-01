from decimal import Decimal
import pytest

from apps.partners.models import Partner


@pytest.mark.django_db
def test_import_request_workflow_customs_and_dashboard(client_a, client_b, company_a, product_a, warehouse_a):
    sup = Partner.objects.create(company=company_a, partner_type="supplier", name="Import Supplier", country="CN")

    # 1. Create Import Request -> server calculates total_value = 1000 * 12.50 = 12500.00
    r = client_a.post("/api/v1/import-requests", {
        "supplier": str(sup.id),
        "destination_warehouse": str(warehouse_a.id),
        "currency": "USD",
        "country_of_origin": "CN",
        "purpose": "Raw material import",
        "estimated_cost": "14000.00",
        "lines": [{"product": str(product_a.id), "quantity": "1000", "unit_price": "12.50"}],
    }, format="json")
    assert r.status_code == 201
    assert Decimal(r.data["total_value"]) == Decimal("12500.00")
    imp_id = r.data["id"]

    # Cross-company isolation
    assert client_b.get(f"/api/v1/import-requests/{imp_id}").status_code == 404

    # 2. Submit -> Return for correction -> Resubmit -> Approve
    assert client_a.post(f"/api/v1/import-requests/{imp_id}/submit").status_code == 200
    ret = client_a.post(f"/api/v1/import-requests/{imp_id}/return-for-correction", {"comment": "Add permit ref"}, format="json")
    assert ret.status_code == 200
    assert ret.data["status"] == "returned"
    assert client_a.post(f"/api/v1/import-requests/{imp_id}/submit").status_code == 200
    app = client_a.post(f"/api/v1/import-requests/{imp_id}/approve", {"comment": "Approved by manager"}, format="json")
    assert app.status_code == 200
    assert app.data["status"] == "approved"
    assert len(app.data["approval_history"]) >= 4

    # 3. Record Customs Clearance & release
    cc = client_a.post("/api/v1/customs-clearances", {
        "import_request": imp_id,
        "declaration_reference": "DEC-2027-001",
        "declaration_date": "2027-02-10",
        "customs_office": "Modjo Customs",
        "declared_value": "12500.00",
        "assessment_amount": "12500.00",
        "duties_and_taxes": "2100.00",
        "currency": "USD",
    }, format="json")
    assert cc.status_code == 201
    rel = client_a.post(f"/api/v1/customs-clearances/{cc.data['id']}/release", format="json")
    assert rel.status_code == 200
    assert rel.data["inspection_status"] == "released"

    # Import request status updated to customs_released
    assert client_a.get(f"/api/v1/import-requests/{imp_id}").data["status"] == "customs_released"

    # 4. Dashboard reflects real DB values
    dash = client_a.get("/api/v1/imports/dashboard")
    assert dash.status_code == 200
    assert dash.data["total_requests"] == 1
    assert dash.data["customs_released"] == 1
    assert Decimal(dash.data["total_import_value"]) == Decimal("12500.00")
