import base64
import hashlib
from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


def _get_fernet() -> Fernet:
    key = getattr(settings, "FIELD_ENCRYPTION_KEY", "")
    if not key:
        raise ImproperlyConfigured("FIELD_ENCRYPTION_KEY must be configured.")
    raw = key.encode("ascii") if isinstance(key, str) else key
    try:
        return Fernet(raw)
    except Exception:
        # Fallback: derive a valid Fernet key if a raw passphrase was provided in env.
        derived = base64.urlsafe_b64encode(hashlib.sha256(raw).digest())
        return Fernet(derived)


def encrypt_value(plaintext: str) -> str:
    if not plaintext:
        return ""
    return _get_fernet().encrypt(plaintext.encode("utf-8")).decode("ascii")


def decrypt_value(ciphertext: str) -> str:
    if not ciphertext:
        return ""
    try:
        return _get_fernet().decrypt(ciphertext.encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError):
        return ""


def mask_account_number(value: str) -> str:
    if not value:
        return ""
    clean = value.strip()
    if len(clean) <= 4:
        return "*" * len(clean)
    return ("*" * max(len(clean) - 4, 4)) + clean[-4:]
