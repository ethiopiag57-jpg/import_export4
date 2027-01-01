import uuid
from django.conf import settings
from django.db import models

from apps.core.models import CompanyScopedModel


class Sequence(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.ForeignKey("accounts.Company", on_delete=models.PROTECT, related_name="sequences", db_index=True)
    doc_type = models.CharField(max_length=20)
    prefix = models.CharField(max_length=20, blank=True)
    year = models.PositiveIntegerField()
    last_number = models.PositiveIntegerField(default=0)
    padding = models.PositiveIntegerField(default=5)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["company", "doc_type", "year"], name="uniq_sequence_company_type_year"),
        ]
        ordering = ["doc_type", "-year"]

    def __str__(self):
        return f"{self.prefix or self.doc_type}-{self.year}-{self.last_number:0{self.padding}d}"


class Attachment(CompanyScopedModel):
    object_type = models.CharField(max_length=80, db_index=True)
    object_id = models.CharField(max_length=80, db_index=True)
    original_name = models.CharField(max_length=255)
    file_key = models.CharField(max_length=255, unique=True)
    mime_type = models.CharField(max_length=120)
    size_bytes = models.PositiveIntegerField()
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="uploaded_attachments",
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["company", "object_type", "object_id"]),
        ]


class CountryRule(CompanyScopedModel):
    """Dated country/regulatory rules (Ethiopia FXD/04/2026, Bangladesh cash incentive, EU EUDR/CBAM)."""

    class RuleType(models.TextChoices):
        FX_SURRENDER = "fx_surrender", "FX Surrender / Retention"
        CASH_INCENTIVE = "cash_incentive", "Export Cash Incentive"
        IMPORT_TAX = "import_tax", "Import Tax / Levy"
        REQUIRED_DOC = "required_doc", "Required Document"
        COMPLIANCE = "compliance", "Compliance (EUDR/CBAM)"

    country_code = models.CharField(max_length=2, db_index=True)
    rule_type = models.CharField(max_length=40, choices=RuleType.choices, db_index=True)
    code = models.CharField(max_length=60)
    name = models.CharField(max_length=255)
    rate = models.DecimalField(max_digits=9, decimal_places=4, null=True, blank=True)
    parameters = models.JSONField(default=dict, blank=True)
    start_date = models.DateField(db_index=True)
    end_date = models.DateField(null=True, blank=True)
    source_document = models.CharField(max_length=255, blank=True)
    verified_by = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["country_code", "rule_type", "-start_date"]
        indexes = [
            models.Index(fields=["company", "country_code", "rule_type", "start_date"]),
        ]
