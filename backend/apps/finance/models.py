from decimal import Decimal
from django.core.validators import MinValueValidator
from django.db import models

from apps.core.models import CompanyScopedModel


class LetterOfCredit(CompanyScopedModel):
    class Direction(models.TextChoices):
        EXPORT = "export", "Export LC"
        IMPORT = "import", "Import LC"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        OPEN = "open", "Open"
        AMENDED = "amended", "Amended"
        PRESENTED = "presented", "Documents Presented"
        SETTLED = "settled", "Settled"
        EXPIRED = "expired", "Expired"

    number = models.CharField(max_length=80, db_index=True)
    direction = models.CharField(max_length=10, choices=Direction.choices, default=Direction.EXPORT)
    partner = models.ForeignKey("partners.Partner", on_delete=models.PROTECT, related_name="lcs", null=True, blank=True)
    bank = models.ForeignKey("partners.BankAccount", on_delete=models.PROTECT, related_name="lcs", null=True, blank=True)
    proforma = models.ForeignKey("sales.Proforma", on_delete=models.PROTECT, null=True, blank=True, related_name="lcs")
    amount = models.DecimalField(max_digits=18, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    currency = models.CharField(max_length=3, default="USD")
    issue_date = models.DateField(null=True, blank=True)
    latest_ship_date = models.DateField(null=True, blank=True, db_index=True)
    expiry_date = models.DateField(db_index=True)
    presentation_days = models.PositiveIntegerField(default=21)
    margin_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN, db_index=True)
    terms = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["company", "number"], name="uniq_lc_company_number"),
        ]


class Payment(CompanyScopedModel):
    class Direction(models.TextChoices):
        INBOUND = "inbound", "Inbound (Receipt)"
        OUTBOUND = "outbound", "Outbound (Payment)"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        APPROVED = "approved", "Approved"

    number = models.CharField(max_length=40, db_index=True)
    direction = models.CharField(max_length=10, choices=Direction.choices, default=Direction.INBOUND)
    partner = models.ForeignKey("partners.Partner", on_delete=models.PROTECT, related_name="payments")
    method = models.CharField(max_length=30, default="bank_transfer")
    reference = models.CharField(max_length=120, blank=True)
    amount = models.DecimalField(max_digits=18, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    bank_charges = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    currency = models.CharField(max_length=3, default="USD")
    exchange_rate = models.DecimalField(max_digits=18, decimal_places=6, default=Decimal("1.000000"))
    payment_date = models.DateField(db_index=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    export_type = models.CharField(max_length=20, choices=[("goods", "Goods"), ("service", "Service")], default="goods")
    fx_surrendered_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    fx_retained_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    realised_fx_gain_loss = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    approved_by = models.ForeignKey("accounts.User", on_delete=models.PROTECT, null=True, blank=True, related_name="approved_payments")
    approved_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-payment_date", "-created_at"]


class PaymentAllocation(CompanyScopedModel):
    payment = models.ForeignKey(Payment, on_delete=models.CASCADE, related_name="allocations")
    invoice = models.ForeignKey("shipping.CommercialInvoice", on_delete=models.PROTECT, related_name="allocations")
    amount = models.DecimalField(max_digits=18, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    realised_fx_diff = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))


class IncentiveClaim(CompanyScopedModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SUBMITTED = "submitted", "Submitted"
        AUDITED = "audited", "Audited"
        RECEIVED = "received", "Received"
        REJECTED = "rejected", "Rejected"

    invoice = models.ForeignKey("shipping.CommercialInvoice", on_delete=models.PROTECT, related_name="incentive_claims")
    sector = models.CharField(max_length=120, blank=True)
    rate_pct = models.DecimalField(max_digits=6, decimal_places=2, validators=[MinValueValidator(0)])
    eligible_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    claimed_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    received_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    claim_date = models.DateField(null=True, blank=True)
    received_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    source_rule_ref = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-created_at"]
