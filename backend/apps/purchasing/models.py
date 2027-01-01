from decimal import Decimal
from django.core.validators import MinValueValidator
from django.db import models

from apps.core.models import CompanyScopedModel, DocumentStatus, Incoterms2020


class SupplierOffer(CompanyScopedModel):
    reference = models.CharField(max_length=40, db_index=True)
    supplier = models.ForeignKey("partners.Partner", on_delete=models.PROTECT, related_name="supplier_offers")
    supplier_name_snapshot = models.CharField(max_length=255, blank=True)
    date = models.DateField()
    valid_until = models.DateField(null=True, blank=True)
    currency = models.CharField(max_length=3, default="USD")
    incoterm = models.CharField(max_length=3, choices=Incoterms2020.choices, default=Incoterms2020.FOB)
    lead_time_days = models.PositiveIntegerField(default=30)
    payment_terms = models.CharField(max_length=255, blank=True)
    total_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    selected = models.BooleanField(default=False)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]


class SupplierOfferLine(CompanyScopedModel):
    offer = models.ForeignKey(SupplierOffer, on_delete=models.CASCADE, related_name="lines")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT)
    sku_snapshot = models.CharField(max_length=80)
    name_snapshot = models.CharField(max_length=255)
    quantity = models.DecimalField(max_digits=18, decimal_places=4, validators=[MinValueValidator(Decimal("0.0001"))])
    unit_price = models.DecimalField(max_digits=18, decimal_places=4, validators=[MinValueValidator(0)])
    line_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))


class PurchaseOrder(CompanyScopedModel):
    number = models.CharField(max_length=40, db_index=True)
    revision = models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=20, choices=DocumentStatus.choices, default=DocumentStatus.DRAFT, db_index=True)
    supplier = models.ForeignKey("partners.Partner", on_delete=models.PROTECT, related_name="purchase_orders")
    supplier_name_snapshot = models.CharField(max_length=255, blank=True)
    offer = models.ForeignKey(SupplierOffer, on_delete=models.PROTECT, null=True, blank=True, related_name="purchase_orders")
    date = models.DateField(db_index=True)
    expected_date = models.DateField(null=True, blank=True)
    currency = models.CharField(max_length=3, default="USD")
    exchange_rate = models.DecimalField(max_digits=18, decimal_places=6, default=Decimal("1.000000"))
    incoterm = models.CharField(max_length=3, choices=Incoterms2020.choices, default=Incoterms2020.FOB)
    payment_terms = models.CharField(max_length=255, blank=True)
    subtotal = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    freight = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    insurance = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    grand_total = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    notes = models.TextField(blank=True)
    approved_by = models.ForeignKey("accounts.User", on_delete=models.PROTECT, null=True, blank=True, related_name="approved_pos")
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["company", "number", "revision"], name="uniq_po_num_rev"),
        ]


class PurchaseOrderLine(CompanyScopedModel):
    purchase_order = models.ForeignKey(PurchaseOrder, on_delete=models.CASCADE, related_name="lines")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT)
    sku_snapshot = models.CharField(max_length=80)
    name_snapshot = models.CharField(max_length=255)
    hs_code_snapshot = models.CharField(max_length=20, blank=True)
    unit_snapshot = models.CharField(max_length=32, default="PCS")
    quantity = models.DecimalField(max_digits=18, decimal_places=4, validators=[MinValueValidator(Decimal("0.0001"))])
    received_qty = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0.0000"), validators=[MinValueValidator(0)])
    unit_price = models.DecimalField(max_digits=18, decimal_places=4, validators=[MinValueValidator(0)])
    line_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))

    @property
    def remaining_qty(self):
        return self.quantity - self.received_qty


class GoodsReceipt(CompanyScopedModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        POSTED = "posted", "Posted"

    number = models.CharField(max_length=40, db_index=True)
    purchase_order = models.ForeignKey(PurchaseOrder, on_delete=models.PROTECT, related_name="receipts")
    warehouse = models.ForeignKey("inventory.Warehouse", on_delete=models.PROTECT, related_name="receipts")
    receipt_date = models.DateField(db_index=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]


class GoodsReceiptLine(CompanyScopedModel):
    receipt = models.ForeignKey(GoodsReceipt, on_delete=models.CASCADE, related_name="lines")
    po_line = models.ForeignKey(PurchaseOrderLine, on_delete=models.PROTECT, related_name="receipt_lines")
    lot_number = models.CharField(max_length=80, blank=True)
    received_qty = models.DecimalField(max_digits=18, decimal_places=4, validators=[MinValueValidator(Decimal("0.0001"))])
    shortage_qty = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"), validators=[MinValueValidator(0)])
    damage_qty = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"), validators=[MinValueValidator(0)])
    notes = models.CharField(max_length=255, blank=True)
