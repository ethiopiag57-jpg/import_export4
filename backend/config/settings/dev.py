import base64
import hashlib
import os
from .base import *  # noqa: F403,F401

DEBUG = os.environ.get("DJANGO_DEBUG", "True").lower() == "true"

SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "dev-only-insecure-secret-key-never-use-in-production-tdocs-2027",
)
ALLOWED_HOSTS = [
    h.strip()
    for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,testserver").split(",")
    if h.strip()
]

if not FIELD_ENCRYPTION_KEY:
    # Deterministic dev-only Fernet key so encrypted bank fields survive restarts in dev.
    _digest = hashlib.sha256(SECRET_KEY.encode("utf-8")).digest()
    FIELD_ENCRYPTION_KEY = base64.urlsafe_b64encode(_digest).decode("ascii")

# Explicit opt-in SQLite for local dev when PostgreSQL is not installed locally.
# Staging, CI, and production always use PostgreSQL.
if os.environ.get("USE_SQLITE_FOR_DEV", "1") == "1" and not os.environ.get("DB_PASSWORD"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
            "CONN_MAX_AGE": 60,
            "OPTIONS": {
                "timeout": 20,
            },
        }
    }

REST_FRAMEWORK = {
    **REST_FRAMEWORK,
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
        "rest_framework.renderers.BrowsableAPIRenderer",
    ],
}
