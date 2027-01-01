import re
from decimal import Decimal
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from apps.core.models import CompanyScopedModel

SWIFT_REGEX = re.compile(r"^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$")


def validate_swift(value: str):
    if value and not SWIFT_REGEX.match(value.strip().upper()):
        raise ValidationError("Invalid SWIFT/BIC code format (must be 8 or 11 characters).")


class Partner(CompanyScopedModel):
    class PartnerType(models.TextChoices):
        BUYER = "buyer", "Buyer"
        SUPPLIER = "supplier", "Supplier"
        SELLER = "seller", "Seller"
        SHIPPER = "shipper", "Shipper"
        CNF = "cnf", "C&F Agent"

    partner_type = models.CharField(max_length=20, choices=PartnerType.choices, db_index=True)
    name = models.CharField(max_length=255, db_index=True)
    country = models.CharField(max_length=2, default="ET", db_index=True)
    tax_id = models.CharField(max_length=100, blank=True, db_index=True)
    email = models.EmailField(blank=True, db_index=True)
    phone = models.CharField(max_length=64, blank=True)
    # Seller / Shipper licence fields
    bin_vat = models.CharField(max_length=100, blank=True)
    erc_no = models.CharField(max_length=100, blank=True)
    erc_date = models.DateField(null=True, blank=True)
    irc_no = models.CharField(max_length=100, blank=True)
    irc_date = models.DateField(null=True, blank=True)
    # C&F agent fields (alphanumeric registration supported)
    cnf_registration_no = models.CharField(max_length=100, blank=True)
    port = models.CharField(max_length=120, blank=True)
    licence_expiry = models.DateField(null=True, blank=True, db_index=True)
    # Section 03: Extended supplier/buyer commercial & verification fields
    registration_no = models.CharField(max_length=100, blank=True)
    preferred_currency = models.CharField(max_length=3, default="USD")
    payment_terms = models.CharField(max_length=255, blank=True)
    delivery_terms = models.CharField(max_length=120, blank=True)
    credit_limit = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"), validators=[MinValueValidator(0)])
    verification_status = models.CharField(
        max_length=20,
        choices=[("unverified", "Unverified"), ("verified", "Verified"), ("rejected", "Rejected")],
        default="unverified",
    )
    verified_by = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="verified_partners")
    verified_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["company", "partner_type", "name"]),
        ]

    def __str__(self):
        return f"{self.name} ({self.partner_type})"


class PartnerAddress(CompanyScopedModel):
    class Kind(models.TextChoices):
        BILLING = "billing", "Billing"
        SHIPPING = "shipping", "Shipping"
        REGISTERED = "registered", "Registered"
        OFFICE = "office", "Office"

    partner = models.ForeignKey(Partner, on_delete=models.CASCADE, related_name="addresses")
    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.BILLING)
    address_text = models.TextField()
    city = models.CharField(max_length=120, blank=True)
    country = models.CharField(max_length=2, blank=True)
    is_primary = models.BooleanField(default=False)

    class Meta:
        ordering = ["-is_primary", "kind"]


class PartnerContact(CompanyScopedModel):
    partner = models.ForeignKey(Partner, on_delete=models.CASCADE, related_name="contacts")
    person = models.CharField(max_length=255)
    title = models.CharField(max_length=120, blank=True)
    phone = models.CharField(max_length=64, blank=True)
    email = models.EmailField(blank=True)
    is_primary = models.BooleanField(default=False)

    class Meta:
        ordering = ["-is_primary", "person"]


class BankAccount(CompanyScopedModel):
    partner = models.ForeignKey(Partner, on_delete=models.CASCADE, related_name="bank_accounts", null=True, blank=True)
    bank_name = models.CharField(max_length=255)
    branch = models.CharField(max_length=255, blank=True)
    account_no_encrypted = models.TextField()
    account_no_last4 = models.CharField(max_length=4, blank=True)
    swift_code = models.CharField(max_length=11, blank=True, validators=[validate_swift])
    currency = models.CharField(max_length=3, default="USD")
    is_default = models.BooleanField(default=False)

    class Meta:
        ordering = ["-is_default", "bank_name"]

    def __str__(self):
        return f"{self.bank_name} ({self.currency})"


class ScreeningResult(CompanyScopedModel):
    class Decision(models.TextChoices):
        CLEAR = "clear", "Clear"
        REVIEW = "review", "Needs Review"
        BLOCKED = "blocked", "Blocked"

    partner = models.ForeignKey(Partner, on_delete=models.CASCADE, related_name="screening_results")
    match_score = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    decision = models.CharField(max_length=20, choices=Decision.choices, default=Decision.CLEAR)
    reason = models.TextField(blank=True)
    list_name = models.CharField(max_length=120, default="Internal Watchlist")
    list_date = models.DateField()
    reviewed_by = models.ForeignKey("accounts.User", on_delete=models.PROTECT, null=True, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class PartnerDispute(CompanyScopedModel):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        IN_REVIEW = "in_review", "In Review"
        RESOLVED = "resolved", "Resolved"
        CLOSED = "closed", "Closed"

    partner = models.ForeignKey(Partner, on_delete=models.CASCADE, related_name="disputes")
    subject = models.CharField(max_length=255)
    description = models.TextField()
    severity = models.CharField(max_length=20, choices=[("low", "Low"), ("medium", "Medium"), ("high", "High")], default="medium")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN)
    resolution_notes = models.TextField(blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class PartnerCommunication(CompanyScopedModel):
    partner = models.ForeignKey(Partner, on_delete=models.CASCADE, related_name="communications")
    channel = models.CharField(max_length=30, choices=[("email", "Email"), ("phone", "Phone"), ("meeting", "Meeting"), ("note", "Note")], default="email")
    subject = models.CharField(max_length=255)
    summary = models.TextField()
    communicated_at = models.DateTimeField()

    class Meta:
        ordering = ["-communicated_at"]
