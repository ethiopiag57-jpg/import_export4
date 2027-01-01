"""
End-to-end integration test covering the complete 14-step import workflow
across accounts, dynamic roles, imports, purchasing, payments, shipping,
cargo engine, customs, warehouse receipts, stock ledger, cost variance,
and import dashboard reporting.
"""
from decimal import Decimal
import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.inventory.models import StockMove
from apps.partners.models import Partner
from apps.shipping.models import CostCode, ShipmentCharge


@pytest.mark.django_db
def test_end_to_end_14_step_import_workflow(client_a, company_a, admin_a, accounts_a, product_a, warehouse_a):
    sup = Partner.objects.create(company=company_a, partner_type="supplier", name="Shanghai Supplier Co", country="CN")

    # 1. Company Admin creates an Import Officer role
    role_res = client_a.post("/api/v1/custom-roles", {
        "name": "Import Officer",
        "code": "e2e_import_officer",
        "data_scope": "company",
        "permission_codes": ["import.view", "import.create", "shipment.create", "shipment.view"],
    }, format="json")
    assert role_res.status_code == 201

    # 2. Company Admin creates an employee and assigns the Import Officer role
    emp_res = client_a.post("/api/v1/employees", {
        "name": "Selam Tadesse",
        "email": "selam@a.test",
        "password": "StrongPassword!123",
        "employee_no": "EMP-E2E-1",
        "base_role": "import_officer",
        "roles": [role_res.data["id"]],
    }, format="json")
    assert emp_res.status_code == 201
    imp_user = User.objects.get(email="selam@a.test")
    imp_client = APIClient()
    imp_client.force_authenticate(user=imp_user)

    # 3. Import Officer creates an Import Request
    ir = imp_client.post("/api/v1/import-requests", {
        "supplier": str(sup.id),
        "destination_warehouse": str(warehouse_a.id),
        "currency": "USD",
        "country_of_origin": "CN",
        "purpose": "E2E test replenishment",
        "lines": [{"product": str(product_a.id), "quantity": "100", "unit_price": "10.00"}],
    }, format="json")
    assert ir.status_code == 201
    ir_id = ir.data["id"]
    assert Decimal(ir.data["total_value"]) == Decimal("1000.00")
    assert imp_client.post(f"/api/v1/import-requests/{ir_id}/submit").status_code == 200

    # 4. Manager/Admin approves the Import Request
    assert client_a.post(f"/api/v1/import-requests/{ir_id}/approve").status_code == 200

    # 5. Create, submit, and approve a Purchase Order; link it to Import Request
    po = client_a.post("/api/v1/purchase-orders", {
        "supplier": str(sup.id),
        "date": "2027-01-10",
        "currency": "USD",
        "incoterm": "FOB",
        "delivery_destination": warehouse_a.name,
        "lines": [{"product": str(product_a.id), "quantity": "100", "unit_price": "10.00"}],
    }, format="json")
    assert po.status_code == 201
    po_id = po.data["id"]
    po_line_id = po.data["lines"][0]["id"]
    assert client_a.post(f"/api/v1/purchase-orders/{po_id}/submit").status_code == 200
    assert client_a.post(f"/api/v1/purchase-orders/{po_id}/approve").status_code == 200
    assert client_a.post(f"/api/v1/import-requests/{ir_id}/link-po", {"purchase_order": po_id}, format="json").status_code == 200

    # 6. Payment created by accounts officer, approved by admin (maker-checker)
    acct_client = APIClient()
    acct_client.force_authenticate(user=accounts_a)
    pay = acct_client.post("/api/v1/payments", {
        "direction": "outbound",
        "partner": str(sup.id),
        "amount": "1000.00",
        "currency": "USD",
        "payment_date": "2027-01-12",
    }, format="json")
    assert pay.status_code == 201
    assert acct_client.post(f"/api/v1/payments/{pay.data['id']}/approve").status_code == 403
    assert client_a.post(f"/api/v1/payments/{pay.data['id']}/approve").status_code == 200

    # 7. Create a multimodal import shipment
    shp = client_a.post("/api/v1/shipments", {
        "direction": "import",
        "purchase_order": po_id,
        "mode": "multimodal",
        "port_of_loading": "Shanghai",
        "port_of_discharge": "Djibouti",
    }, format="json")
    assert shp.status_code == 201
    shp_id = shp.data["id"]

    # 8. Calculate package CBM (100 cartons, 60x40x50 cm = 12.000000 CBM)
    pkg = client_a.post("/api/v1/cargo-packages", {
        "shipment": shp_id,
        "product": str(product_a.id),
        "package_code": "CTN-E2E",
        "quantity": 100,
        "length": "60", "width": "40", "height": "50", "dimension_unit": "cm",
        "net_weight": "10", "gross_weight": "11",
    }, format="json")
    assert pkg.status_code == 201
    assert Decimal(pkg.data["calculated_cbm"]) == Decimal("12.000000")

    # 9. Seed container catalogue & estimate containers
    assert client_a.post("/api/v1/container-specs/seed-defaults").status_code == 200
    est = client_a.post("/api/v1/cargo/estimate-containers", {
        "total_cbm": pkg.data["calculated_cbm"],
        "total_gross_kg": pkg.data["total_gross_kg"],
    }, format="json")
    assert est.status_code == 200
    assert est.data["estimated_containers"] == 1

    # 10. Customs clearance recorded and released
    cc = client_a.post("/api/v1/customs-clearances", {
        "import_request": ir_id,
        "shipment": shp_id,
        "declaration_reference": "E2E-DEC-01",
        "declaration_date": "2027-02-01",
        "customs_office": "Modjo Customs",
        "declared_value": "1000.00",
        "assessment_amount": "1000.00",
        "duties_and_taxes": "150.00",
        "currency": "USD",
    }, format="json")
    assert cc.status_code == 201
    assert client_a.post(f"/api/v1/customs-clearances/{cc.data['id']}/release").status_code == 200

    # 11. Warehouse records Goods Receipt & posts to immutable stock ledger
    grn = client_a.post("/api/v1/receipts", {
        "purchase_order": po_id,
        "warehouse": str(warehouse_a.id),
        "receipt_date": "2027-02-05",
        "lines": [{
            "po_line": po_line_id,
            "lot_number": "LOT-E2E-1",
            "received_qty": "98",
            "shortage_qty": "2",
            "damage_qty": "1",
            "inspection_result": "partial",
            "warehouse_location": "ZONE-A/RACK-01",
        }],
    }, format="json")
    assert grn.status_code == 201
    assert Decimal(grn.data["lines"][0]["accepted_qty"]) == Decimal("97.0000")
    assert client_a.post(f"/api/v1/receipts/{grn.data['id']}/post").status_code == 200
    assert StockMove.objects.filter(company=company_a, product=product_a, reference_id=grn.data["id"]).exists()

    # 12. Record freight expenses & check estimated vs actual variance
    cost_code = CostCode.objects.create(company=company_a, code="E2EFRT", name="Freight", group="main_freight")
    ShipmentCharge.objects.create(
        company=company_a, shipment_id=shp_id, cost_code=cost_code,
        description="Ocean + Rail", estimated_amount=Decimal("500.00"), actual_amount=Decimal("550.00"),
    )
    var = client_a.get(f"/api/v1/shipments/{shp_id}/cost-variance")
    assert var.status_code == 200
    assert Decimal(var.data["variance"]) == Decimal("50.00")

    # 13. Complete import & verify live dashboard
    assert client_a.post(f"/api/v1/import-requests/{ir_id}/update-status", {"status": "completed"}, format="json").status_code == 200
    dash = client_a.get("/api/v1/imports/dashboard")
    assert dash.status_code == 200
    assert dash.data["completed"] == 1
    assert Decimal(dash.data["total_import_value"]) == Decimal("1000.00")
