import uuid
from decimal import Decimal, ROUND_HALF_UP
from django.conf import settings
from django.db import models

TWO_PLACES = Decimal("0.01")
FOUR_PLACES = Decimal("0.0001")
SIX_PLACES = Decimal("0.000001")


def round_money(value) -> Decimal:
    return Decimal(str(value or 0)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def round_qty(value) -> Decimal:
    return Decimal(str(value or 0)).quantize(FOUR_PLACES, rounding=ROUND_HALF_UP)


def round_rate(value) -> Decimal:
    return Decimal(str(value or 0)).quantize(SIX_PLACES, rounding=ROUND_HALF_UP)


class Incoterms2020(models.TextChoices):
    EXW = "EXW", "EXW - Ex Works"
    FCA = "FCA", "FCA - Free Carrier"
    CPT = "CPT", "CPT - Carriage Paid To"
    CIP = "CIP", "CIP - Carriage and Insurance Paid To"
    DAP = "DAP", "DAP - Delivered at Place"
    DPU = "DPU", "DPU - Delivered at Place Unloaded"
    DDP = "DDP", "DDP - Delivered Duty Paid"
    FAS = "FAS", "FAS - Free Alongside Ship"
    FOB = "FOB", "FOB - Free on Board"
    CFR = "CFR", "CFR - Cost and Freight"
    CIF = "CIF", "CIF - Cost, Insurance and Freight"


class DocumentStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    SUBMITTED = "submitted", "Submitted"
    APPROVED = "approved", "Approved"
    ISSUED = "issued", "Issued"
    REVISED = "revised", "Revised"
    CLOSED = "closed", "Closed"
    CANCELLED = "cancelled", "Cancelled"


ALLOWED_STATUS_TRANSITIONS = {
    DocumentStatus.DRAFT: {DocumentStatus.SUBMITTED, DocumentStatus.CANCELLED},
    DocumentStatus.SUBMITTED: {DocumentStatus.APPROVED, DocumentStatus.DRAFT, DocumentStatus.CANCELLED},
    DocumentStatus.APPROVED: {DocumentStatus.ISSUED, DocumentStatus.REVISED, DocumentStatus.CANCELLED},
    DocumentStatus.ISSUED: {DocumentStatus.REVISED, DocumentStatus.CLOSED, DocumentStatus.CANCELLED},
    DocumentStatus.REVISED: set(),
    DocumentStatus.CLOSED: set(),
    DocumentStatus.CANCELLED: set(),
}


class CompanyScopedModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.ForeignKey(
        "accounts.Company",
        on_delete=models.PROTECT,
        related_name="%(app_label)s_%(class)s_set",
        db_index=True,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="%(app_label)s_%(class)s_created",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    version = models.PositiveIntegerField(default=1)

    class Meta:
        abstract = True


_ONES = [
    "", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine",
    "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen",
    "Seventeen", "Eighteen", "Nineteen",
]
_TENS = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]
_SCALES = ["", "Thousand", "Million", "Billion", "Trillion"]


def _int_to_words(n: int) -> str:
    if n == 0:
        return "Zero"
    words = []
    scale_idx = 0
    while n > 0:
        chunk = n % 1000
        if chunk:
            parts = []
            hundreds, rem = divmod(chunk, 100)
            if hundreds:
                parts.append(f"{_ONES[hundreds]} Hundred")
            if rem >= 20:
                t, o = divmod(rem, 10)
                parts.append(_TENS[t] + (f" {_ONES[o]}" if o else ""))
            elif rem > 0:
                parts.append(_ONES[rem])
            if _SCALES[scale_idx]:
                parts.append(_SCALES[scale_idx])
            words.insert(0, " ".join(parts))
        n //= 1000
        scale_idx += 1
    return " ".join(words)


def amount_in_words(amount: Decimal, currency: str = "USD") -> str:
    rounded = round_money(amount)
    negative = rounded < 0
    rounded = abs(rounded)
    whole = int(rounded)
    cents = int((rounded - Decimal(whole)) * 100)
    prefix = "Minus " if negative else ""
    text = f"{prefix}{currency.upper()} {_int_to_words(whole)}"
    if cents:
        text += f" and {cents:02d}/100"
    return text + " Only"
