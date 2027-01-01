from apps.core.logging import get_request_id, redact_sensitive
from .models import AuditLog, Notification, OutboxEvent


def log_action(company, actor, action: str, object_type: str, object_id, before=None, after=None):
    return AuditLog.objects.create(
        company=company,
        actor=actor,
        action=action,
        object_type=object_type,
        object_id=str(object_id),
        before=redact_sensitive(before) if before is not None else None,
        after=redact_sensitive(after) if after is not None else None,
        request_id=get_request_id(),
    )


def emit_event(company, event_type: str, event_key: str, payload=None):
    """Idempotent event outbox helper — safe to call on retry."""
    event, _created = OutboxEvent.objects.get_or_create(
        event_key=event_key,
        defaults={
            "company": company,
            "event_type": event_type,
            "payload": redact_sensitive(payload or {}),
        },
    )
    return event


def notify_user(company, user, title: str, message: str, level: str = "info", link: str = ""):
    return Notification.objects.create(
        company=company,
        user=user,
        title=title,
        message=message,
        level=level,
        link=link,
    )
