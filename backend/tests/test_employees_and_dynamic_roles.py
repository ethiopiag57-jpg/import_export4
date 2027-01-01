from decimal import Decimal
import pytest
from rest_framework.test import APIClient

from apps.accounts.models import Role, User
from apps.core.permissions import user_approval_limit, user_data_scope, user_has_permission


@pytest.mark.django_db
def test_custom_role_permissions_and_employee_enforcement(client_a, client_b, company_a):
    # 1. Seed / fetch permission catalog
    perms = client_a.get("/api/v1/permissions")
    assert perms.status_code == 200
    assert any(p["code"] == "import.approve" for p in perms.data)

    # 2. Company Admin creates a custom role: Warehouse Officer
    role_res = client_a.post("/api/v1/custom-roles", {
        "name": "Warehouse Officer",
        "code": "warehouse_officer",
        "data_scope": "warehouse",
        "approval_limit": "50000.00",
        "permission_codes": ["warehouse.view", "warehouse.receive", "warehouse.transfer"],
    }, format="json")
    assert role_res.status_code == 201
    wh_role_id = role_res.data["id"]

    # 3. Cross-company isolation: Company B cannot see or edit Company A's role
    assert client_b.get(f"/api/v1/custom-roles/{wh_role_id}").status_code == 404

    # 4. Create an employee and assign the custom role
    emp_res = client_a.post("/api/v1/employees", {
        "name": "Kebede Alemu",
        "email": "kebede@a.test",
        "password": "StrongPassword!123",
        "employee_no": "EMP-101",
        "job_title": "Warehouse Officer",
        "base_role": "import_officer",
        "roles": [wh_role_id],
    }, format="json")
    assert emp_res.status_code == 201
    emp_id = emp_res.data["id"]

    emp_user = User.objects.get(email="kebede@a.test")
    assert user_has_permission(emp_user, "warehouse.receive") is True
    assert user_has_permission(emp_user, "payment.approve") is False
    assert user_has_permission(emp_user, "role.manage") is False
    assert user_data_scope(emp_user) == "warehouse"
    assert user_approval_limit(emp_user) == Decimal("50000.00")

    # 5. Direct API enforcement: employee cannot create roles or manage employees
    emp_client = APIClient()
    emp_client.force_authenticate(user=emp_user)
    assert emp_client.get("/api/v1/custom-roles").status_code == 403
    assert emp_client.post("/api/v1/custom-roles", {"name": "Hack", "code": "hack"}, format="json").status_code == 403
    assert emp_client.get("/api/v1/employees").status_code == 403

    # 6. Role change takes effect immediately without redeploying
    upd = client_a.patch(f"/api/v1/custom-roles/{wh_role_id}", {
        "version": role_res.data["version"],
        "permission_codes": ["warehouse.view", "employee.view"],
    }, format="json")
    assert upd.status_code == 200
    assert user_has_permission(emp_user, "employee.view") is True
    assert user_has_permission(emp_user, "warehouse.receive") is False
    assert emp_client.get("/api/v1/employees").status_code == 200

    # 7. Reset password, revoke sessions, deactivate & activity log
    assert client_a.post(f"/api/v1/employees/{emp_id}/reset-password").status_code == 200
    assert client_a.post(f"/api/v1/employees/{emp_id}/revoke-sessions").status_code == 200
    act = client_a.get(f"/api/v1/employees/{emp_id}/activity")
    assert act.status_code == 200

    deact = client_a.post(f"/api/v1/employees/{emp_id}/deactivate")
    assert deact.status_code == 200
    emp_user = User.objects.get(pk=emp_user.pk)
    assert user_has_permission(emp_user, "employee.view") is False

    # Reactivate
    react = client_a.post(f"/api/v1/employees/{emp_id}/activate")
    assert react.status_code == 200

    # 8. Effective permissions & CSV export
    eff = client_a.get(f"/api/v1/employees/{emp_id}/effective-permissions")
    assert eff.status_code == 200
    assert "warehouse.view" in eff.data["permission_codes"]
    assert "warehouse" in eff.data["data_scopes"]

    csv_res = client_a.get("/api/v1/employees/export-csv")
    assert csv_res.status_code == 200
    assert "kebede@a.test" in csv_res.content.decode("utf-8")

    # 9. Role duplicate, deactivate, activate & history
    dup = client_a.post(f"/api/v1/custom-roles/{wh_role_id}/duplicate")
    assert dup.status_code == 201
    dup_id = dup.data["id"]
    assert dup.data["code"] != role_res.data["code"]
    assert client_a.post(f"/api/v1/custom-roles/{dup_id}/deactivate").data["is_active"] is False
    assert client_a.post(f"/api/v1/custom-roles/{dup_id}/activate").data["is_active"] is True
    hist = client_a.get("/api/v1/custom-roles/history")
    assert hist.status_code == 200
    assert len(hist.data) >= 3

    # 10. Employee suspend & unlock
    assert client_a.post(f"/api/v1/employees/{emp_id}/suspend").status_code == 200
    assert client_a.post(f"/api/v1/employees/{emp_id}/unlock").status_code == 200
