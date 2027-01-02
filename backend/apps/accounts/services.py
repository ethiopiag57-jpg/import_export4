import base64
import hashlib
import hmac
import secrets
import struct
import time
from datetime import timedelta
from django.conf import settings
from django.core.mail import send_mail
from django.contrib.auth.hashers import check_password, make_password
from django.core.cache import cache
from django.utils import timezone

from django.db import transaction
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.core.crypto import decrypt_value, encrypt_value
from .models import (
    Company,
    CompanyBranch,
    CompanyRegistration,
    CompanySetting,
    CompanySubscription,
    EmployeeProfile,
    Invitation,
    Membership,
    PasswordResetToken,
    Permission,
    Role,
    RoleChoices,
    SubscriptionPlan,
    TwoFactorDevice,
    User,
)


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _lockout_key(email: str) -> str:
    return f"login_fail:{email.lower().strip()}"


def is_login_locked(email: str) -> bool:
    attempts = cache.get(_lockout_key(email), 0)
    return attempts >= settings.LOGIN_MAX_ATTEMPTS


def record_login_failure(email: str) -> int:
    key = _lockout_key(email)
    attempts = cache.get(key, 0) + 1
    cache.set(key, attempts, timeout=settings.LOGIN_LOCKOUT_SECONDS)
    return attempts


def clear_login_failures(email: str) -> None:
    cache.delete(_lockout_key(email))


def create_password_reset(email: str):
    """Return raw token if user exists, else None. Callers always return the same response."""
    user = User.objects.filter(email=email.lower().strip(), is_active=True).first()
    if not user:
        return None
    raw_token = secrets.token_urlsafe(32)
    PasswordResetToken.objects.create(
        user=user,
        token_hash=hash_token(raw_token),
        expires_at=timezone.now() + timedelta(hours=settings.PASSWORD_RESET_EXPIRY_HOURS),
    )
    if getattr(settings, "EMAIL_HOST", ""):
        try:
            reset_url = f"{getattr(settings, 'FRONTEND_URL', 'https://import-export4.vercel.app')}/login?reset_token={raw_token}"
            send_mail(
                subject="T Docs 2.0 — Reset Your Password",
                message=(
                    f"Hello {user.name or user.email},\n\n"
                    f"A password reset was requested for your T Docs 2.0 account.\n"
                    f"Use this link to set a new password (expires in {settings.PASSWORD_RESET_EXPIRY_HOURS} hours):\n\n"
                    f"{reset_url}\n\n"
                    f"Reset token: {raw_token}\n\n"
                    f"If you did not request this, you can safely ignore this email."
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[user.email],
                fail_silently=False,
            )
        except Exception:
            import logging
            logging.getLogger(__name__).exception("Failed to send password reset email")
    return raw_token


def confirm_password_reset(raw_token: str, new_password: str) -> bool:
    token_obj = PasswordResetToken.objects.select_related("user").filter(
        token_hash=hash_token(raw_token),
        used_at__isnull=True,
        expires_at__gt=timezone.now(),
    ).first()
    if not token_obj:
        return False
    user = token_obj.user
    user.set_password(new_password)
    user.save(update_fields=["password"])
    token_obj.used_at = timezone.now()
    token_obj.save(update_fields=["used_at"])
    clear_login_failures(user.email)
    return True


def create_invitation(company, email: str, role: str, invited_by: User):
    raw_token = secrets.token_urlsafe(32)
    inv = Invitation.objects.create(
        company=company,
        email=email.lower().strip(),
        role=role,
        token_hash=hash_token(raw_token),
        invited_by=invited_by,
        expires_at=timezone.now() + timedelta(hours=settings.INVITATION_EXPIRY_HOURS),
    )
    if getattr(settings, "EMAIL_HOST", ""):
        try:
            invite_url = f"{getattr(settings, 'FRONTEND_URL', 'https://import-export4.vercel.app')}/login?invite_token={raw_token}"
            send_mail(
                subject=f"T Docs 2.0 — Invitation to join {company.name}",
                message=(
                    f"Hello,\n\n"
                    f"{invited_by.name or invited_by.email} invited you to join {company.name} on T Docs 2.0 as {role.replace('_', ' ')}.\n\n"
                    f"Accept your invitation (expires in {settings.INVITATION_EXPIRY_HOURS} hours):\n\n"
                    f"{invite_url}\n\n"
                    f"Invitation token: {raw_token}\n"
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[inv.email],
                fail_silently=False,
            )
        except Exception:
            import logging
            logging.getLogger(__name__).exception("Failed to send employee invitation email")
    return inv, raw_token


def accept_invitation(raw_token: str, name: str, password: str):
    inv = Invitation.objects.select_related("company").filter(
        token_hash=hash_token(raw_token),
        accepted_at__isnull=True,
        expires_at__gt=timezone.now(),
    ).first()
    if not inv:
        return None
    user = User.objects.create_user(email=inv.email, password=password, name=name)
    Membership.objects.create(user=user, company=inv.company, role=inv.role, is_active=True)
    inv.accepted_at = timezone.now()
    inv.save(update_fields=["accepted_at"])
    return user


# Pure-Python RFC 6238 TOTP (no extra dependency required)
def generate_totp_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def _totp_code(secret_b32: str, counter: int) -> str:
    padded = secret_b32 + "=" * ((8 - len(secret_b32) % 8) % 8)
    key = base64.b32decode(padded.upper())
    msg = struct.pack(">Q", counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code = (struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF) % 1000000
    return f"{code:06d}"


def verify_totp(secret_b32: str, code: str, window: int = 1) -> bool:
    if not code or not code.isdigit() or len(code) != 6:
        return False
    current = int(time.time() // 30)
    for step in range(-window, window + 1):
        if hmac.compare_digest(_totp_code(secret_b32, current + step), code):
            return True
    return False


def setup_two_factor(user: User):
    secret = generate_totp_secret()
    recovery_codes = [secrets.token_hex(4).upper() for _ in range(8)]
    hashed = [make_password(c) for c in recovery_codes]
    device, _ = TwoFactorDevice.objects.update_or_create(
        user=user,
        defaults={
            "secret_encrypted": encrypt_value(secret),
            "is_enabled": False,
            "recovery_codes_hashed": hashed,
        },
    )
    return device, secret, recovery_codes


def verify_user_two_factor(user: User, code: str) -> bool:
    device = TwoFactorDevice.objects.filter(user=user, is_enabled=True).first()
    if not device:
        return True
    secret = decrypt_value(device.secret_encrypted)
    if verify_totp(secret, code):
        return True
    # Check recovery codes
    for idx, hashed in enumerate(device.recovery_codes_hashed):
        if check_password(code.strip().upper(), hashed):
            codes = list(device.recovery_codes_hashed)
            codes.pop(idx)
            device.recovery_codes_hashed = codes
            device.save(update_fields=["recovery_codes_hashed"])
            return True
    return False


# ---------------------------------------------------------------------------
# Section 01: Multi-Company Lifecycle, Registration & Subscription Helpers
# ---------------------------------------------------------------------------

def get_active_subscription(company: Company):
    sub = CompanySubscription.objects.select_related("plan").filter(company=company).first()
    if not sub:
        return None
    if sub.status in (CompanySubscription.Status.CANCELLED, CompanySubscription.Status.EXPIRED):
        return None
    if sub.ends_at and sub.ends_at < timezone.now().date():
        return None
    return sub


def check_employee_limit(company: Company) -> None:
    sub = get_active_subscription(company)
    if not sub or sub.plan.max_employees is None:
        return
    active_count = company.memberships.filter(is_active=True).count()
    pending_invites = company.invitations.filter(accepted_at__isnull=True, expires_at__gt=timezone.now()).count()
    if active_count + pending_invites >= sub.plan.max_employees:
        raise PermissionDenied(
            f"Employee limit ({sub.plan.max_employees}) reached for plan '{sub.plan.name}'."
        )


def check_branch_limit(company: Company) -> None:
    sub = get_active_subscription(company)
    if not sub or sub.plan.max_branches is None:
        return
    count = CompanyBranch.objects.filter(company=company).count()
    if count >= sub.plan.max_branches:
        raise PermissionDenied(
            f"Branch limit ({sub.plan.max_branches}) reached for plan '{sub.plan.name}'."
        )


def has_feature_access(company: Company, feature_name: str) -> bool:
    from .models import CompanySetting, PlatformModule
    pmod = PlatformModule.objects.filter(code=feature_name).first()
    if pmod is not None and not pmod.is_enabled:
        return False
    setting = CompanySetting.objects.filter(company=company).first()
    if setting and isinstance(setting.extra, dict):
        overrides = setting.extra.get("module_overrides") or {}
        if feature_name in overrides:
            return bool(overrides[feature_name])
    sub = get_active_subscription(company)
    if not sub:
        return True  # No subscription configured yet -> allow dev/default workspaces
    features = sub.plan.features or {}
    if feature_name not in features:
        return True
    return bool(features[feature_name])


def _append_reg_history(reg: CompanyRegistration, action: str, actor, note: str = ""):
    history = list(reg.history or [])
    history.append({
        "action": action,
        "actor": actor.email if actor else "system",
        "note": note,
        "at": timezone.now().isoformat(),
    })
    reg.history = history


@transaction.atomic
def approve_company_registration(
    reg: CompanyRegistration,
    reviewer: User,
    plan: SubscriptionPlan = None,
    admin_password: str = "",
):
    if reg.status == CompanyRegistration.Status.APPROVED and reg.approved_company_id:
        raise ValidationError({"status": ["This registration is already approved."]})

    existing_user = User.objects.filter(email=reg.admin_email.lower().strip()).first()
    if existing_user and hasattr(existing_user, "membership"):
        raise ValidationError({"admin_email": ["This admin email already belongs to another company."]})

    company = Company.objects.create(
        name=reg.company_name,
        registration_no=reg.registration_no,
        business_type=reg.business_type or "import_export",
        tin=reg.tin,
        trade_licence_no=reg.trade_licence_no,
        country=reg.country,
        base_currency=reg.base_currency,
        supported_currencies=[reg.base_currency, "USD"] if reg.base_currency != "USD" else ["USD"],
        address=reg.address,
        email=reg.company_email,
        phone=reg.company_phone,
        status=Company.Status.ACTIVE,
    )
    CompanySetting.objects.create(company=company, updated_by=reviewer)

    chosen_plan = plan or reg.requested_plan
    if chosen_plan:
        CompanySubscription.objects.create(
            company=company,
            plan=chosen_plan,
            status=CompanySubscription.Status.ACTIVE,
            starts_at=timezone.now().date(),
        )

    temp_password = admin_password or secrets.token_urlsafe(12)
    admin_user = existing_user or User.objects.create_user(
        email=reg.admin_email.lower().strip(),
        password=temp_password,
        name=reg.admin_name,
    )
    Membership.objects.create(
        user=admin_user,
        company=company,
        role=RoleChoices.COMPANY_ADMIN,
        is_active=True,
    )

    reg.status = CompanyRegistration.Status.APPROVED
    reg.approved_company = company
    reg.reviewed_by = reviewer
    reg.reviewed_at = timezone.now()
    reg.review_reason = "Approved and workspace activated."
    _append_reg_history(reg, "approved", reviewer, f"Created company {company.name}")
    reg.save()
    return company, admin_user, (temp_password if not existing_user and not admin_password else None)


@transaction.atomic
def reject_company_registration(reg: CompanyRegistration, reviewer: User, reason: str):
    if not reason or not reason.strip():
        raise ValidationError({"reason": ["A rejection reason is required."]})
    reg.status = CompanyRegistration.Status.REJECTED
    reg.review_reason = reason.strip()
    reg.reviewed_by = reviewer
    reg.reviewed_at = timezone.now()
    _append_reg_history(reg, "rejected", reviewer, reason.strip())
    reg.save()
    return reg


@transaction.atomic
def request_info_company_registration(reg: CompanyRegistration, reviewer: User, reason: str):
    if not reason or not reason.strip():
        raise ValidationError({"reason": ["Specify what additional information is required."]})
    reg.status = CompanyRegistration.Status.INFO_REQUESTED
    reg.review_reason = reason.strip()
    reg.reviewed_by = reviewer
    reg.reviewed_at = timezone.now()
    _append_reg_history(reg, "info_requested", reviewer, reason.strip())
    reg.save()
    return reg


@transaction.atomic
def suspend_company(company: Company, actor: User, reason: str = ""):
    company.status = Company.Status.SUSPENDED
    company.suspended_reason = (reason or "").strip()
    company.suspended_at = timezone.now()
    company.version += 1
    company.save(update_fields=["status", "suspended_reason", "suspended_at", "version", "updated_at"])
    return company


@transaction.atomic
def activate_company(company: Company, actor: User):
    company.status = Company.Status.ACTIVE
    company.suspended_reason = ""
    company.suspended_at = None
    company.version += 1
    company.save(update_fields=["status", "suspended_reason", "suspended_at", "version", "updated_at"])
    return company


# ---------------------------------------------------------------------------
# Section 02: Default Permissions Catalog, Dynamic Roles & Session Revocation
# ---------------------------------------------------------------------------

DEFAULT_PERMISSIONS = [
    ("import.view", "imports", "view", "View import records and orders"),
    ("import.create", "imports", "create", "Create import orders and offers"),
    ("import.update", "imports", "update", "Update import records"),
    ("import.approve", "imports", "approve", "Approve import orders"),
    ("export.view", "exports", "view", "View export quotations, proformas and orders"),
    ("export.create", "exports", "create", "Create export sales documents"),
    ("export.update", "exports", "update", "Update export sales documents"),
    ("export.approve", "exports", "approve", "Approve export documents"),
    ("shipment.view", "shipping", "view", "View shipments and transport details"),
    ("shipment.create", "shipping", "create", "Create shipments and documents"),
    ("shipment.book", "shipping", "book", "Book carriers and containers"),
    ("shipment.close", "shipping", "close", "Close completed shipments"),
    ("finance.view", "finance", "view", "View financial records and LCs"),
    ("payment.create", "finance", "create", "Create inbound/outbound payments"),
    ("payment.approve", "finance", "approve", "Approve payments (maker-checker)"),
    ("warehouse.view", "warehouse", "view", "View warehouses and stock balances"),
    ("warehouse.receive", "warehouse", "receive", "Receive goods into warehouse"),
    ("warehouse.transfer", "warehouse", "transfer", "Transfer stock between warehouses"),
    ("warehouse.dispatch", "warehouse", "dispatch", "Dispatch/issue stock for shipment"),
    ("reports.view", "reports", "view", "View operational and financial reports"),
    ("reports.export", "reports", "export", "Export reports to CSV/Excel"),
    ("employee.view", "employees", "view", "View employee directory"),
    ("employee.manage", "employees", "manage", "Create, update and deactivate employees"),
    ("role.manage", "roles", "manage", "Create and edit dynamic roles and permissions"),
]


def ensure_default_permissions():
    """Idempotently seed the module/action permission catalog."""
    existing = set(Permission.objects.values_list("code", flat=True))
    to_create = [
        Permission(code=code, module=mod, action=act, description=desc)
        for code, mod, act, desc in DEFAULT_PERMISSIONS
        if code not in existing
    ]
    if to_create:
        Permission.objects.bulk_create(to_create, ignore_conflicts=True)
    return Permission.objects.all()


def revoke_user_sessions(user: User) -> int:
    """Delete all active Django sessions belonging to a user."""
    from django.contrib.sessions.models import Session

    deleted = 0
    for session in Session.objects.filter(expire_date__gte=timezone.now()):
        data = session.get_decoded()
        if str(data.get("_auth_user_id")) == str(user.pk):
            session.delete()
            deleted += 1
    return deleted


@transaction.atomic
def create_employee_account(
    company: Company,
    email: str,
    name: str,
    password: str,
    base_role: str = RoleChoices.VIEWER,
    employee_no: str = "",
    phone: str = "",
    branch=None,
    department=None,
    job_title: str = "",
    supervisor=None,
    date_joined=None,
    roles=None,
    warehouses=None,
):
    check_employee_limit(company)
    email_norm = email.lower().strip()
    if User.objects.filter(email=email_norm).exists():
        raise ValidationError({"email": ["A user with this email already exists."]})
    user = User.objects.create_user(email=email_norm, password=password, name=name)
    membership = Membership.objects.create(user=user, company=company, role=base_role, is_active=True)
    profile = EmployeeProfile.objects.create(
        company=company,
        membership=membership,
        employee_no=employee_no or "",
        phone=phone or "",
        branch=branch,
        department=department,
        job_title=job_title or "",
        supervisor=supervisor,
        date_joined=date_joined or timezone.now().date(),
        employment_status=EmployeeProfile.EmploymentStatus.ACTIVE,
    )
    if roles:
        profile.roles.set(roles)
    if warehouses:
        profile.warehouses.set(warehouses)
    return profile
