from django.db import models

from apps.core.models import CompanyScopedModel


class AutomationRule(CompanyScopedModel):
    name = models.CharField(max_length=120)
    trigger_event = models.CharField(max_length=120, db_index=True)
    action_type = models.CharField(max_length=80)
    config = models.JSONField(default=dict, blank=True)
    is_enabled = models.BooleanField(default=True)
    requires_human_approval = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]


class AutomationRun(CompanyScopedModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"

    rule = models.ForeignKey(AutomationRule, on_delete=models.CASCADE, related_name="runs")
    event_key = models.CharField(max_length=255, db_index=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    error = models.TextField(blank=True)
    output = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["rule", "event_key"], name="uniq_automation_run_rule_event"),
        ]


class TaskTemplate(CompanyScopedModel):
    name = models.CharField(max_length=120)
    trigger_entity = models.CharField(max_length=60, default="sales_order")
    items = models.JSONField(default=list, help_text="List of {title, due_offset_days, default_role}")


class Task(CompanyScopedModel):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        IN_PROGRESS = "in_progress", "In Progress"
        DONE = "done", "Done"
        ESCALATED = "escalated", "Escalated"

    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    object_type = models.CharField(max_length=60, blank=True)
    object_id = models.CharField(max_length=80, blank=True)
    owner = models.ForeignKey("accounts.User", on_delete=models.PROTECT, null=True, blank=True, related_name="assigned_tasks")
    due_date = models.DateField(null=True, blank=True, db_index=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN, db_index=True)

    class Meta:
        ordering = ["due_date", "-created_at"]


class DocumentExtraction(CompanyScopedModel):
    """Stores assisted extraction suggestions; never applied without human confirmation."""

    class Status(models.TextChoices):
        SUGGESTED = "suggested", "Suggested"
        CONFIRMED = "confirmed", "Confirmed"
        REJECTED = "rejected", "Rejected"

    attachment = models.ForeignKey("documents.Attachment", on_delete=models.PROTECT, null=True, blank=True)
    doc_type = models.CharField(max_length=60)
    model_name = models.CharField(max_length=120, default="manual-assist")
    confidence = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    extracted_fields = models.JSONField(default=dict)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SUGGESTED)
    reviewer = models.ForeignKey("accounts.User", on_delete=models.PROTECT, null=True, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
