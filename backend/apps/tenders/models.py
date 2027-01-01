from decimal import Decimal
from django.core.validators import MinValueValidator
from django.db import models

from apps.core.models import CompanyScopedModel


class Tender(CompanyScopedModel):
    class Status(models.TextChoices):
        IDENTIFIED = "identified", "Identified"
        PREPARING = "preparing", "Preparing Bid"
        SUBMITTED = "submitted", "Submitted"
        WON = "won", "Won"
        LOST = "lost", "Lost"
        CANCELLED = "cancelled", "Cancelled"

    class GoNoGo(models.TextChoices):
        PENDING = "pending", "Pending"
        GO = "go", "Go"
        NO_GO = "no_go", "No-Go"

    reference = models.CharField(max_length=80, db_index=True)
    title = models.CharField(max_length=255)
    issuer = models.CharField(max_length=255)
    buyer = models.ForeignKey("partners.Partner", on_delete=models.PROTECT, null=True, blank=True, related_name="tenders")
    closing_at = models.DateTimeField(db_index=True)
    timezone_name = models.CharField(max_length=64, default="UTC")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.IDENTIFIED, db_index=True)
    go_no_go = models.CharField(max_length=15, choices=GoNoGo.choices, default=GoNoGo.PENDING)
    go_no_go_reason = models.TextField(blank=True)
    estimated_value = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    currency = models.CharField(max_length=3, default="USD")
    # Bid security tracking
    bid_security_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"), validators=[MinValueValidator(0)])
    bid_security_bank = models.CharField(max_length=255, blank=True)
    bid_security_expiry = models.DateField(null=True, blank=True)
    bid_security_returned_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["closing_at"]


class TenderTask(CompanyScopedModel):
    tender = models.ForeignKey(Tender, on_delete=models.CASCADE, related_name="tasks")
    title = models.CharField(max_length=255)
    owner = models.ForeignKey("accounts.User", on_delete=models.PROTECT, null=True, blank=True, related_name="tender_tasks")
    due_date = models.DateField(null=True, blank=True)
    is_done = models.BooleanField(default=False)

    class Meta:
        ordering = ["due_date", "created_at"]
