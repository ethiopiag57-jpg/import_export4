from datetime import date
import pytest
from rest_framework.test import APIClient

from apps.accounts.models import (
    Company,
    CompanyBranch,
    CompanyRegistration,
    CompanySubscription,
    Department,
    Membership,
    RoleChoices,
    SubscriptionPlan,
    User,
)


@pytest.fixture
def super_admin(db):
    return User.objects.create_superuser(
        email="super@platform.test",
        password="StrongPassword!123",
        name="Platform Super Admin",
    )


@pytest.fixture
def super_client(super_admin):
    c = APIClient()
    c.force_authenticate(user=super_admin)
    return c


@pytest.fixture
def basic_plan(db):
    return SubscriptionPlan.objects.create(
        code="basic",
        name="Basic",
        max_employees=2,
        max_branches=1,
        features={"import": True, "export": True, "logistics": True, "reporting": True, "integrations": False},
    )


@pytest.mark.django_db
def test_register_approve_two_companies_and_isolation(super_client, basic_plan):
    anon = APIClient()

    # 1. Submit two separate company registrations
    r1 = anon.post("/api/v1/company-registrations/apply", {
        "company_name": "Alpha Trade PLC",
        "registration_no": "REG-001",
        "tin": "TIN-1001",
        "country": "ET",
        "base_currency": "ETB",
        "company_email": "info@alpha.test",
        "admin_name": "Alpha Admin",
        "admin_email": "admin@alpha.test",
        "requested_plan": str(basic_plan.id),
    }, format="json")
    assert r1.status_code == 201
    reg1_id = r1.data["id"]

    r2 = anon.post("/api/v1/company-registrations/apply", {
        "company_name": "Beta Exports Ltd",
        "registration_no": "REG-002",
        "tin": "TIN-2002",
        "country": "ET",
        "base_currency": "ETB",
        "company_email": "info@beta.test",
        "admin_name": "Beta Admin",
        "admin_email": "admin@beta.test",
        "requested_plan": str(basic_plan.id),
    }, format="json")
    assert r2.status_code == 201
    reg2_id = r2.data["id"]

    # 2. Approve both
    a1 = super_client.post(f"/api/v1/platform/registrations/{reg1_id}/approve", {
        "plan_id": str(basic_plan.id),
        "admin_password": "StrongPassword!123",
    }, format="json")
    assert a1.status_code == 200
    assert a1.data["status"] == "approved"

    a2 = super_client.post(f"/api/v1/platform/registrations/{reg2_id}/approve", {
        "plan_id": str(basic_plan.id),
        "admin_password": "StrongPassword!123",
    }, format="json")
    assert a2.status_code == 200

    # 3. Log in as each company admin & create branch + department
    c1 = APIClient()
    c1.force_authenticate(user=User.objects.get(email="admin@alpha.test"))
    c2 = APIClient()
    c2.force_authenticate(user=User.objects.get(email="admin@beta.test"))

    b1 = c1.post("/api/v1/company/branches", {"code": "HQ", "name": "Alpha HQ"}, format="json")
    assert b1.status_code == 201
    b1_id = b1.data["id"]

    # Subscription branch limit (max_branches=1)
    b1_second = c1.post("/api/v1/company/branches", {"code": "BR2", "name": "Alpha Branch 2"}, format="json")
    assert b1_second.status_code == 403

    # Department creation
    d1 = c1.post("/api/v1/company/departments", {"code": "EXP", "name": "Export", "branch": b1_id}, format="json")
    assert d1.status_code == 201

    # 4. Company isolation: Beta cannot see Alpha's branch or department
    assert c2.get(f"/api/v1/company/branches/{b1_id}").status_code == 404
    assert c2.get(f"/api/v1/company/departments/{d1.data['id']}").status_code == 404

    # Regular company admin cannot access platform admin APIs
    assert c1.get("/api/v1/platform/dashboard").status_code == 403
    assert c1.get("/api/v1/platform/companies").status_code == 403


@pytest.mark.django_db
def test_registration_reject_and_request_info(super_client):
    anon = APIClient()
    r = anon.post("/api/v1/company-registrations/apply", {
        "company_name": "Pending Co",
        "company_email": "info@pending.test",
        "admin_name": "Owner",
        "admin_email": "owner@pending.test",
    }, format="json")
    reg_id = r.data["id"]

    # Request info requires reason
    assert super_client.post(f"/api/v1/platform/registrations/{reg_id}/request-info", {"reason": ""}, format="json").status_code == 400
    info = super_client.post(f"/api/v1/platform/registrations/{reg_id}/request-info", {"reason": "Upload TIN certificate"}, format="json")
    assert info.status_code == 200
    assert info.data["status"] == "info_requested"

    # Reject requires reason
    rej = super_client.post(f"/api/v1/platform/registrations/{reg_id}/reject", {"reason": "Invalid licence"}, format="json")
    assert rej.status_code == 200
    assert rej.data["status"] == "rejected"


@pytest.mark.django_db
def test_company_suspension_and_reactivation(super_client, company_a, admin_a):
    from apps.accounts.services import clear_login_failures
    clear_login_failures(admin_a.email)
    # Suspend Company A
    s = super_client.post(f"/api/v1/platform/companies/{company_a.id}/suspend", {"reason": "Overdue invoice"}, format="json")
    assert s.status_code == 200
    assert s.data["status"] == "suspended"

    # Login blocked while suspended
    login_client = APIClient()
    r_login = login_client.post("/api/v1/auth/login", {"email": admin_a.email, "password": "StrongPassword!123"}, format="json")
    assert r_login.status_code == 403
    assert r_login.data["code"] == "company_suspended"

    # Company dashboard blocked while suspended
    from apps.accounts.models import User
    fresh_admin = User.objects.get(pk=admin_a.pk)
    authed = APIClient()
    authed.force_authenticate(user=fresh_admin)
    assert authed.get("/api/v1/company/dashboard").status_code == 403

    # Reactivate Company A
    act = super_client.post(f"/api/v1/platform/companies/{company_a.id}/activate", format="json")
    assert act.status_code == 200
    assert act.data["status"] == "active"

    # Access restored
    authed_reactivated = APIClient()
    authed_reactivated.force_authenticate(user=User.objects.get(pk=admin_a.pk))
    assert authed_reactivated.get("/api/v1/company/dashboard").status_code == 200


@pytest.mark.django_db
def test_subscription_employee_limit(company_a, admin_a, basic_plan):
    CompanySubscription.objects.create(
        company=company_a,
        plan=basic_plan,
        status=CompanySubscription.Status.ACTIVE,
        starts_at=date(2027, 1, 1),
    )
    c = APIClient()
    c.force_authenticate(user=admin_a)

    # Already 1 employee (admin_a), max_employees=2 -> first invite allowed
    i1 = c.post("/api/v1/invitations", {"email": "emp1@a.test", "role": RoleChoices.MERCHANDISER}, format="json")
    assert i1.status_code == 201

    # Second invite exceeds max_employees=2
    i2 = c.post("/api/v1/invitations", {"email": "emp2@a.test", "role": RoleChoices.MERCHANDISER}, format="json")
    assert i2.status_code == 403

    # Module access restricted by subscription: basic_plan has integrations=False
    integ = c.post("/api/v1/integrations", {"category": "bank", "provider_name": "Test Bank"}, format="json")
    assert integ.status_code == 403


@pytest.mark.django_db
def test_super_admin_modules_settings_security_support_and_reports(super_client, client_a, company_a):
    # 0. Platform dashboard, public plans & company usage
    pub_plans = APIClient().get("/api/v1/public/plans")
    assert pub_plans.status_code == 200
    dash = super_client.get("/api/v1/platform/dashboard")
    assert dash.status_code == 200
    assert "recent_activities" in dash.data
    usage_res = super_client.get(f"/api/v1/platform/companies/{company_a.id}/usage")
    assert usage_res.status_code == 200
    assert "branch_list" in usage_res.data and "user_list" in usage_res.data

    # 1. Seed & toggle platform module
    seed = super_client.post("/api/v1/platform/modules/seed-defaults")
    assert seed.status_code == 200
    assert seed.data["total"] >= 12
    mods = super_client.get("/api/v1/platform/modules").data["results"]
    imp_mod = next(m for m in mods if m["code"] == "import")
    assert super_client.post(f"/api/v1/platform/modules/{imp_mod['id']}/toggle").data["is_enabled"] is False
    # Platform-wide disable blocks company access
    assert client_a.get("/api/v1/import-requests").status_code == 403
    assert super_client.post(f"/api/v1/platform/modules/{imp_mod['id']}/toggle").data["is_enabled"] is True

    # Per-company & per-plan module access matrix
    mat = super_client.get("/api/v1/platform/modules/matrix")
    assert mat.status_code == 200
    assert len(mat.data["modules"]) >= 12
    assert super_client.post("/api/v1/platform/modules/set-company-module", {"company_id": str(company_a.id), "module_code": "import", "state": "disabled"}, format="json").status_code == 200
    assert client_a.get("/api/v1/import-requests").status_code == 403
    assert super_client.post("/api/v1/platform/modules/set-company-module", {"company_id": str(company_a.id), "module_code": "import", "state": "default"}, format="json").status_code == 200
    assert client_a.get("/api/v1/import-requests").status_code == 200

    # 2. Platform settings
    ps = super_client.get("/api/v1/platform/settings")
    assert ps.status_code == 200
    upd = super_client.patch("/api/v1/platform/settings", {"platform_name": "T Docs Enterprise", "version": ps.data["version"]}, format="json")
    assert upd.status_code == 200
    assert upd.data["platform_name"] == "T Docs Enterprise"

    # 3. Security center
    sec = super_client.get("/api/v1/platform/security")
    assert sec.status_code == 200
    assert "active_sessions" in sec.data

    # 4. Support ticket from Company A -> Super Admin replies & resolves
    tkt = client_a.post("/api/v1/support-tickets", {"subject": "Need customs help", "description": "Cannot upload PDF", "priority": "high"}, format="json")
    assert tkt.status_code == 201
    tid = tkt.data["id"]
    rep = super_client.post(f"/api/v1/platform/support-tickets/{tid}/reply", {"message": "Checking now"}, format="json")
    assert rep.status_code == 200
    assert len(rep.data["messages"]) == 2
    assert super_client.post(f"/api/v1/platform/support-tickets/{tid}/set-status", {"status": "resolved"}, format="json").data["status"] == "resolved"

    # 5. Platform reports
    rep_res = super_client.get("/api/v1/platform/reports/companies")
    assert rep_res.status_code == 200
    assert rep_res.data["count"] >= 1
