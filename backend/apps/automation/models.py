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


# ---------------------------------------------------------------------------
# Section 10: Configurable Approval Workflows & External Integration Registry
# ---------------------------------------------------------------------------

class WorkflowDefinition(CompanyScopedModel):
    """Configurable multi-stage approval workflow per module, amount, branch, or dept."""

    name = models.CharField(max_length=120)
    module = models.CharField(max_length=40, db_index=True, help_text="imports, exports, purchasing, sales, finance, shipping")
    trigger_event = models.CharField(max_length=80)
    stages = models.JSONField(default=list, help_text="Ordered list of {order, name, role, min_amount, deadline_hours, escalate_to}")
    amount_threshold = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    branch = models.ForeignKey("accounts.CompanyBranch", on_delete=models.SET_NULL, null=True, blank=True, related_name="workflows")
    department = models.ForeignKey("accounts.Department", on_delete=models.SET_NULL, null=True, blank=True, related_name="workflows")
    required_documents = models.JSONField(default=list, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["module", "name"]
        constraints = [
            models.UniqueConstraint(fields=["company", "name"], name="uniq_workflow_company_name"),
        ]


class IntegrationConfig(CompanyScopedModel):
    """Honest status registry for external integrations (never stores raw secrets or fakes success)."""

    class Category(models.TextChoices):
        BANK = "bank", "Bank"
        PAYMENT = "payment", "Payment Provider"
        EMAIL = "email", "Email Provider"
        SMS = "sms", "SMS Provider"
        WHATSAPP = "whatsapp", "WhatsApp Provider"
        CARRIER = "carrier", "Shipping / Airline / Rail"
        CUSTOMS = "customs", "Customs System"
        ACCOUNTING = "accounting", "Accounting System"
        STORAGE = "storage", "Cloud Storage"

    class Status(models.TextChoices):
        NOT_CONFIGURED = "not_configured", "Not Configured (Manual Mode)"
        CONFIGURED = "configured", "Configured"
        ERROR = "error", "Error"

    category = models.CharField(max_length=30, choices=Category.choices, db_index=True)
    provider_name = models.CharField(max_length=120)
    endpoint_url = models.URLField(blank=True)
    is_enabled = models.BooleanField(default=False)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.NOT_CONFIGURED)
    last_checked_at = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["category", "provider_name"]
