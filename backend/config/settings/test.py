import base64
import hashlib
import os
from .base import *  # noqa: F403,F401

DEBUG = False
SECRET_KEY = "test-only-secret-key-tdocs-2027-do-not-use-in-production"
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "testserver"]

_digest = hashlib.sha256(SECRET_KEY.encode("utf-8")).digest()
FIELD_ENCRYPTION_KEY = base64.urlsafe_b64encode(_digest).decode("ascii")

# Use PostgreSQL in CI / when DB_ENGINE=postgresql or TEST_USE_POSTGRES=1.
# Allow explicit SQLite local run only when Postgres is unavailable locally.
if os.environ.get("TEST_USE_POSTGRES", "0") == "1":
    pass  # Keep PostgreSQL DATABASES from base.py
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": ":memory:",
        }
    }

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "tdocs-tests",
    }
}

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]
CELERY_TASK_ALWAYS_EAGER = True
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
