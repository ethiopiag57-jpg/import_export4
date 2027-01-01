import base64
import hashlib
import hmac
import secrets
import struct
import time
from datetime import timedelta
from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.core.cache import cache
from django.utils import timezone

from apps.core.crypto import decrypt_value, encrypt_value
from .models import Invitation, Membership, PasswordResetToken, TwoFactorDevice, User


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
