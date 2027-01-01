import pytest
from django.core.exceptions import PermissionDenied
from rest_framework.test import APIClient

from apps.accounts.services import verify_totp, _totp_code
from apps.audit.models import AuditLog


@pytest.mark.django_db
def test_login_lockout_and_logout(admin_a):
    client = APIClient()
    for _ in range(5):
        r = client.post("/api/v1/auth/login", {"email": admin_a.email, "password": "wrong"}, format="json")
        assert r.status_code == 401
    r_locked = client.post("/api/v1/auth/login", {"email": admin_a.email, "password": "StrongPassword!123"}, format="json")
    assert r_locked.status_code == 429

    # Password reset returns uniform response for unknown emails
    r_known = client.post("/api/v1/auth/password-reset", {"email": admin_a.email}, format="json")
    r_unknown = client.post("/api/v1/auth/password-reset", {"email": "nobody@nowhere.test"}, format="json")
    assert r_known.status_code == 200
    assert r_unknown.status_code == 200
    assert r_known.data == r_unknown.data


@pytest.mark.django_db
def test_company_isolation_and_cross_company_fk(client_a, client_b, buyer_a, buyer_b, product_a, product_b):
    # Company A creates a quotation
    res = client_a.post("/api/v1/quotations", {
        "buyer": str(buyer_a.id),
        "date": "2027-01-01",
        "currency": "USD",
        "incoterm": "FOB",
        "lines": [{"product": str(product_a.id), "quantity": "10", "unit_price": "15.00"}],
    }, format="json")
    assert res.status_code == 201
    qt_id = res.data["id"]

    # Company B requests Company A's quotation by ID -> 404
    assert client_b.get(f"/api/v1/quotations/{qt_id}").status_code == 404
    assert client_b.get(f"/api/v1/partners/{buyer_a.id}").status_code == 404
    assert client_b.get(f"/api/v1/products/{product_a.id}").status_code == 404

    # Company A cannot reference Company B's buyer or product
    cross = client_a.post("/api/v1/quotations", {
        "buyer": str(buyer_b.id),
        "date": "2027-01-01",
        "currency": "USD",
        "incoterm": "FOB",
        "lines": [{"product": str(product_a.id), "quantity": "1", "unit_price": "10.00"}],
    }, format="json")
    assert cross.status_code == 400


@pytest.mark.django_db
def test_viewer_read_only_and_audit_immutable(company_a, admin_a, viewer_a, buyer_a):
    vc = APIClient()
    vc.force_authenticate(user=viewer_a)
    assert vc.get("/api/v1/partners").status_code == 200
    assert vc.post("/api/v1/partners", {"partner_type": "buyer", "name": "Blocked", "country": "US"}, format="json").status_code == 403

    log = AuditLog.objects.create(company=company_a, actor=admin_a, action="test", object_type="partner", object_id=buyer_a.id)
    with pytest.raises(PermissionDenied):
        log.action = "tampered"
        log.save()
    with pytest.raises(PermissionDenied):
        log.delete()


@pytest.mark.django_db
def test_bank_account_masking_for_non_finance(client_a, viewer_a, buyer_a):
    res = client_a.post(f"/api/v1/partners/{buyer_a.id}/banks", {
        "bank_name": "Demo Bank",
        "account_no": "123456789012",
        "swift_code": "COBADEFFXXX",
        "currency": "USD",
    }, format="json")
    assert res.status_code == 201
    assert res.data["account_no_display"] == "123456789012"

    vc = APIClient()
    vc.force_authenticate(user=viewer_a)
    masked = vc.get(f"/api/v1/partners/{buyer_a.id}/banks")
    assert masked.status_code == 200
    assert masked.data[0]["account_no_display"].endswith("9012")
    assert "12345678" not in masked.data[0]["account_no_display"]


@pytest.mark.django_db
def test_optimistic_locking_returns_409(client_a, product_a):
    r1 = client_a.patch(f"/api/v1/products/{product_a.id}", {"name": "Updated Once", "version": 1}, format="json")
    assert r1.status_code == 200
    assert r1.data["version"] == 2
    r_stale = client_a.patch(f"/api/v1/products/{product_a.id}", {"name": "Stale Write", "version": 1}, format="json")
    assert r_stale.status_code == 409


@pytest.mark.django_db
def test_totp_verification():
    import time
    secret = "JBSWY3DPEHPK3PXP"
    code = _totp_code(secret, int(time.time() // 30))
    assert verify_totp(secret, code) is True
    assert verify_totp(secret, "000000") is False or code == "000000"
