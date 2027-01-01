from decimal import Decimal
from django.core.validators import MinValueValidator
from django.db import models

from apps.core.models import CompanyScopedModel, DocumentStatus, Incoterms2020


class SalesDocumentBase(CompanyScopedModel):
    number = models.CharField(max_length=40, db_index=True)
    revision = models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=20, choices=DocumentStatus.choices, default=DocumentStatus.DRAFT, db_index=True)
    buyer = models.ForeignKey("partners.Partner", on_delete=models.PROTECT, related_name="%(class)s_buyer_set")
    buyer_name_snapshot = models.CharField(max_length=255, blank=True)
    buyer_address_snapshot = models.TextField(blank=True)
    date = models.DateField(db_index=True)
    currency = models.CharField(max_length=3, default="USD")
    exchange_rate = models.DecimalField(max_digits=18, decimal_places=6, default=Decimal("1.000000"), validators=[MinValueValidator(0)])
    incoterm = models.CharField(max_length=3, choices=Incoterms2020.choices, default=Incoterms2020.FOB)
    # Totals (server calculated only)
    subtotal = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    discount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"), validators=[MinValueValidator(0)])
    freight = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"), validators=[MinValueValidator(0)])
    insurance = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"), validators=[MinValueValidator(0)])
    other_charges = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"), validators=[MinValueValidator(0)])
    grand_total = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    amount_in_words = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    rejection_reason = models.TextField(blank=True)
    cancel_reason = models.TextField(blank=True)
    approved_by = models.ForeignKey("accounts.User", on_delete=models.PROTECT, null=True, blank=True, related_name="%(class)s_approved")
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        abstract = True


class SalesLineBase(CompanyScopedModel):
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT)
    sku_snapshot = models.CharField(max_length=80)
    name_snapshot = models.CharField(max_length=255)
    hs_code_snapshot = models.CharField(max_length=20, blank=True)
    unit_snapshot = models.CharField(max_length=32, default="PCS")
    quantity = models.DecimalField(max_digits=18, decimal_places=4, validators=[MinValueValidator(Decimal("0.0001"))])
    unit_price = models.DecimalField(max_digits=18, decimal_places=4, validators=[MinValueValidator(0)])
    line_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))

    class Meta:
        abstract = True


class Quotation(SalesDocumentBase):
    valid_until = models.DateField(null=True, blank=True)
    parent = models.ForeignKey("self", on_delete=models.PROTECT, null=True, blank=True, related_name="revisions")

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["company", "number", "revision"], name="uniq_quotation_num_rev"),
        ]


class QuotationLine(SalesLineBase):
    quotation = models.ForeignKey(Quotation, on_delete=models.CASCADE, related_name="lines")

    class Meta:
        ordering = ["created_at"]


class Proforma(SalesDocumentBase):
    quotation = models.ForeignKey(Quotation, on_delete=models.PROTECT, null=True, blank=True, related_name="proformas")
    parent = models.ForeignKey("self", on_delete=models.PROTECT, null=True, blank=True, related_name="revisions")
    port_of_loading = models.CharField(max_length=120, blank=True)
    port_of_discharge = models.CharField(max_length=120, blank=True)
    shipping_method = models.CharField(max_length=40, default="sea")
    delivery_date = models.DateField(null=True, blank=True)
    payment_terms = models.CharField(max_length=255, blank=True)
    bank = models.ForeignKey("partners.BankAccount", on_delete=models.PROTECT, null=True, blank=True, related_name="proformas")

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["company", "number", "revision"], name="uniq_proforma_num_rev"),
        ]


class ProformaLine(SalesLineBase):
    proforma = models.ForeignKey(Proforma, on_delete=models.CASCADE, related_name="lines")

    class Meta:
        ordering = ["created_at"]


class SalesOrder(SalesDocumentBase):
    class FulfillmentStatus(models.TextChoices):
        CONFIRMED = "confirmed", "Sales Order Confirmed"
        STOCK_RESERVED = "stock_reserved", "Stock Reserved"
        PREPARATION = "preparation", "Production / Preparation"
        PACKING = "packing", "Packing"
        SHIPMENT_READY = "shipment_ready", "Shipment Ready"
        DISPATCHED = "dispatched", "Dispatched"
        DELIVERED = "delivered", "Delivered"
        CLOSED = "closed", "Closed"

    proforma = models.ForeignKey(Proforma, on_delete=models.PROTECT, null=True, blank=True, related_name="sales_orders")
    tender = models.ForeignKey("tenders.Tender", on_delete=models.PROTECT, null=True, blank=True, related_name="sales_orders")
    port_of_loading = models.CharField(max_length=120, blank=True)
    port_of_discharge = models.CharField(max_length=120, blank=True)
    delivery_date = models.DateField(null=True, blank=True)
    payment_terms = models.CharField(max_length=255, blank=True)
    over_shipment_tolerance_pct = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"), validators=[MinValueValidator(0)])
    fulfillment_status = models.CharField(
        max_length=25,
        choices=FulfillmentStatus.choices,
        default=FulfillmentStatus.CONFIRMED,
        db_index=True,
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["company", "number", "revision"], name="uniq_sales_order_num_rev"),
        ]


class SalesOrderLine(SalesLineBase):
    sales_order = models.ForeignKey(SalesOrder, on_delete=models.CASCADE, related_name="lines")
    shipped_qty = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0.0000"), validators=[MinValueValidator(0)])

    class Meta:
        ordering = ["created_at"]

    @property
    def remaining_qty(self):
        return self.quantity - self.shipped_qty


# ---------------------------------------------------------------------------
# Section 05: Buyer Inquiry (leads into Quotation -> Proforma -> SalesOrder)
# ---------------------------------------------------------------------------

class BuyerInquiry(CompanyScopedModel):
    class Status(models.TextChoices):
        NEW = "new", "New Inquiry"
        QUOTED = "quoted", "Quotation Prepared"
        WON = "won", "Accepted / Won"
        LOST = "lost", "Lost"

    number = models.CharField(max_length=40, db_index=True)
    buyer = models.ForeignKey("partners.Partner", on_delete=models.PROTECT, related_name="buyer_inquiries")
    country = models.CharField(max_length=2, blank=True)
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT, related_name="buyer_inquiries")
    quantity = models.DecimalField(max_digits=18, decimal_places=4, validators=[MinValueValidator(Decimal("0.0001"))])
    required_quality = models.CharField(max_length=255, blank=True)
    packaging = models.CharField(max_length=255, blank=True)
    target_price = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"), validators=[MinValueValidator(0)])
    currency = models.CharField(max_length=3, default="USD")
    delivery_destination = models.CharField(max_length=255, blank=True)
    required_delivery_date = models.DateField(null=True, blank=True)
    payment_preference = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.NEW, db_index=True)
    converted_quotation = models.ForeignKey(Quotation, on_delete=models.SET_NULL, null=True, blank=True, related_name="source_inquiries")
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["company", "number"], name="uniq_inquiry_company_number"),
        ]
