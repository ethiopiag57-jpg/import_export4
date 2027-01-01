from decimal import Decimal
from django.core.validators import MinValueValidator
from django.db import models

from apps.core.models import CompanyScopedModel


class Product(CompanyScopedModel):
    sku = models.CharField(max_length=80, db_index=True)
    name = models.CharField(max_length=255, db_index=True)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=120, blank=True, db_index=True)
    hs_code = models.CharField(max_length=20, blank=True, db_index=True)
    hs_code_bd = models.CharField(max_length=20, blank=True)
    unit = models.CharField(max_length=32, default="PCS")
    net_wt = models.DecimalField(max_digits=14, decimal_places=4, default=Decimal("0"), validators=[MinValueValidator(0)])
    gross_wt = models.DecimalField(max_digits=14, decimal_places=4, default=Decimal("0"), validators=[MinValueValidator(0)])
    cbm = models.DecimalField(max_digits=14, decimal_places=6, default=Decimal("0"), validators=[MinValueValidator(0)])
    cost = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"), validators=[MinValueValidator(0)])
    packing_cost = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"), validators=[MinValueValidator(0)])
    selling_price = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"), validators=[MinValueValidator(0)])
    currency = models.CharField(max_length=3, default="USD")
    incentive_pct = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0"), validators=[MinValueValidator(0)])
    # Inventory planning inputs
    avg_daily_use = models.DecimalField(max_digits=14, decimal_places=4, default=Decimal("0"), validators=[MinValueValidator(0)])
    lead_time_days = models.PositiveIntegerField(default=0)
    safety_stock = models.DecimalField(max_digits=14, decimal_places=4, default=Decimal("0"), validators=[MinValueValidator(0)])
    # Section 03: Extended catalogue fields
    country_of_origin = models.CharField(max_length=2, blank=True)
    package_dimensions = models.CharField(max_length=120, blank=True)
    moq = models.DecimalField(max_digits=14, decimal_places=4, default=Decimal("1"), validators=[MinValueValidator(0)])
    certificates_notes = models.TextField(blank=True)
    photo_key = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["sku"]
        constraints = [
            models.UniqueConstraint(fields=["company", "sku"], name="uniq_product_company_sku"),
            models.CheckConstraint(condition=models.Q(cost__gte=0), name="chk_product_cost_nonneg"),
            models.CheckConstraint(condition=models.Q(net_wt__gte=0), name="chk_product_net_wt_nonneg"),
        ]

    def __str__(self):
        return f"{self.sku} - {self.name}"


class Catalogue(CompanyScopedModel):
    partner = models.ForeignKey("partners.Partner", on_delete=models.PROTECT, null=True, blank=True, related_name="catalogues")
    title = models.CharField(max_length=255)
    currency = models.CharField(max_length=3, default="USD")
    notes = models.TextField(blank=True)
    valid_until = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class CatalogueItem(CompanyScopedModel):
    catalogue = models.ForeignKey(Catalogue, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="catalogue_items")
    # Snapshots so master-data edits do not alter issued catalogues
    sku_snapshot = models.CharField(max_length=80)
    name_snapshot = models.CharField(max_length=255)
    hs_code_snapshot = models.CharField(max_length=20, blank=True)
    unit_snapshot = models.CharField(max_length=32, default="PCS")
    moq = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("1"), validators=[MinValueValidator(0)])
    price = models.DecimalField(max_digits=18, decimal_places=4, validators=[MinValueValidator(0)])
    currency = models.CharField(max_length=3, default="USD")

    class Meta:
        ordering = ["sku_snapshot"]


class CatalogueSendLog(CompanyScopedModel):
    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        SENT = "sent", "Sent"
        FAILED = "failed", "Failed"

    catalogue = models.ForeignKey(Catalogue, on_delete=models.CASCADE, related_name="send_logs")
    recipients = models.JSONField(default=list)
    subject = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.QUEUED)
    error = models.TextField(blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class HSCode(CompanyScopedModel):
    """HS code classification with verification & change history."""

    code = models.CharField(max_length=20, db_index=True)
    description = models.TextField()
    chapter = models.CharField(max_length=4, blank=True, db_index=True)
    heading = models.CharField(max_length=6, blank=True)
    country_code = models.CharField(max_length=2, blank=True, default="ET")
    tariff_notes = models.TextField(blank=True)
    classification_notes = models.TextField(blank=True)
    required_certificates = models.JSONField(default=list, blank=True)
    permit_requirements = models.TextField(blank=True)
    ai_suggested = models.BooleanField(default=False)
    verified = models.BooleanField(default=False)
    verified_by = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="verified_hs_codes")
    verified_at = models.DateTimeField(null=True, blank=True)
    history = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["code"]
        constraints = [
            models.UniqueConstraint(fields=["company", "code", "country_code"], name="uniq_hs_company_code_country"),
        ]

    def __str__(self):
        return f"{self.code} ({self.country_code})"
