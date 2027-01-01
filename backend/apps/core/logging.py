import contextvars
import json
import logging
from datetime import datetime, timezone

_request_id_var = contextvars.ContextVar("request_id", default="-")

SENSITIVE_KEYS = {
    "password",
    "token",
    "secret",
    "authorization",
    "cookie",
    "csrf",
    "account_no",
    "account_number",
    "recovery_code",
    "totp",
}


def set_request_id(value: str) -> None:
    _request_id_var.set(value)


def get_request_id() -> str:
    return _request_id_var.get()


def redact_sensitive(data):
    if isinstance(data, dict):
        result = {}
        for k, v in data.items():
            lower = str(k).lower()
            if any(s in lower for s in SENSITIVE_KEYS):
                result[k] = "***REDACTED***"
            else:
                result[k] = redact_sensitive(v)
        return result
    if isinstance(data, list):
        return [redact_sensitive(item) for item in data]
    return data


class RequestIDFilter(logging.Filter):
    def filter(self, record):
        record.request_id = get_request_id()
        return True


class JSONFormatter(logging.Formatter):
    def format(self, record):
        payload = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "request_id": getattr(record, "request_id", "-"),
            "message": record.getMessage(),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        if hasattr(record, "extra_data") and isinstance(record.extra_data, dict):
            payload["data"] = redact_sensitive(record.extra_data)
        return json.dumps(payload, default=str)
