from decimal import Decimal
from django.core.validators import MinValueValidator
from django.db import models

from apps.core.models import CompanyScopedModel, DocumentStatus, Incoterms2020


class PurchaseRequest(CompanyScopedModel):
    number = models.CharField(max_length=40, db_index=True)
    department = models.ForeignKey("accounts.Department", on_delete=models.SET_NULL, null=True, blank=True, related_name="purchase_requests")
    needed_by = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=DocumentStatus.choices, default=DocumentStatus.DRAFT, db_index=True)
    justification = models.TextField(blank=True)
    rejection_reason = models.TextField(blank=True)
    approved_by = models.ForeignKey("accounts.User", on_delete=models.PROTECT, null=True, blank=True, related_name="approved_prs")
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["company", "number"], name="uniq_pr_company_number"),
        ]


class PurchaseRequestLine(CompanyScopedModel):
    purchase_request = models.ForeignKey(PurchaseRequest, on_delete=models.CASCADE, related_name="lines")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT)
    sku_snapshot = models.CharField(max_length=80)
    name_snapshot = models.CharField(max_length=255)
    quantity = models.DecimalField(max_digits=18, decimal_places=4, validators=[MinValueValidator(Decimal("0.0001"))])
    estimated_unit_price = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"), validators=[MinValueValidator(0)])
    notes = models.CharField(max_length=255, blank=True)


class SupplierRFQ(CompanyScopedModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ISSUED = "issued", "Issued"
        CLOSED = "closed", "Closed"

    number = models.CharField(max_length=40, db_index=True)
    purchase_request = models.ForeignKey(PurchaseRequest, on_delete=models.PROTECT, null=True, blank=True, related_name="rfqs")
    suppliers = models.ManyToManyField("partners.Partner", blank=True, related_name="rfqs")
    issue_date = models.DateField()
    closing_date = models.DateField(null=True, blank=True)
    currency = models.CharField(max_length=3, default="USD")
    incoterm = models.CharField(max_length=3, choices=Incoterms2020.choices, default=Incoterms2020.FOB)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT, db_index=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["company", "number"], name="uniq_rfq_company_number"),
        ]


class SupplierRFQLine(CompanyScopedModel):
    rfq = models.ForeignKey(SupplierRFQ, on_delete=models.CASCADE, related_name="lines")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT)
    sku_snapshot = models.CharField(max_length=80)
    name_snapshot = models.CharField(max_length=255)
    quantity = models.DecimalField(max_digits=18, decimal_places=4, validators=[MinValueValidator(Decimal("0.0001"))])
    specs = models.CharField(max_length=255, blank=True)


class SupplierOffer(CompanyScopedModel):
    reference = models.CharField(max_length=40, db_index=True)
    rfq = models.ForeignKey(SupplierRFQ, on_delete=models.SET_NULL, null=True, blank=True, related_name="offers")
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
    parent = models.ForeignKey("self", on_delete=models.PROTECT, null=True, blank=True, related_name="revisions")
    delivery_destination = models.CharField(max_length=255, blank=True)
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
    inspection_result = models.CharField(
        max_length=20,
        choices=[("pending", "Pending"), ("passed", "Passed"), ("partial", "Partial"), ("rejected", "Rejected")],
        default="pending",
    )
    warehouse_location = models.CharField(max_length=120, blank=True)
    notes = models.CharField(max_length=255, blank=True)

    @property
    def accepted_qty(self):
        return max(Decimal("0"), self.received_qty - self.damage_qty)


# ---------------------------------------------------------------------------
# Section 04: Complete Import Management (ImportRequest & CustomsClearance)
# ---------------------------------------------------------------------------

class ImportRequest(CompanyScopedModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SUBMITTED = "submitted", "Pending Approval"
        RETURNED = "returned", "Returned for Correction"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        PO_ISSUED = "po_issued", "Purchase Order Issued"
        CARGO_READY = "cargo_ready", "Cargo Ready"
        BOOKED = "booked", "Shipment Booked"
        IN_TRANSIT = "in_transit", "In Transit"
        ARRIVED = "arrived", "Arrived"
        CUSTOMS_PROCESSING = "customs_processing", "Customs Processing"
        CUSTOMS_RELEASED = "customs_released", "Customs Released"
        WAREHOUSE_RECEIPT = "warehouse_receipt", "Warehouse Receipt"
        COMPLETED = "completed", "Completed"

    number = models.CharField(max_length=40, db_index=True)
    requester = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="import_requests")
    department = models.ForeignKey("accounts.Department", on_delete=models.SET_NULL, null=True, blank=True, related_name="import_requests")
    branch = models.ForeignKey("accounts.CompanyBranch", on_delete=models.SET_NULL, null=True, blank=True, related_name="import_requests")
    supplier = models.ForeignKey("partners.Partner", on_delete=models.PROTECT, related_name="import_requests")
    destination_warehouse = models.ForeignKey("inventory.Warehouse", on_delete=models.SET_NULL, null=True, blank=True, related_name="import_requests")
    purchase_order = models.ForeignKey(PurchaseOrder, on_delete=models.SET_NULL, null=True, blank=True, related_name="import_requests")
    shipment = models.ForeignKey("shipping.Shipment", on_delete=models.SET_NULL, null=True, blank=True, related_name="import_requests")
    currency = models.CharField(max_length=3, default="USD")
    total_value = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    estimated_cost = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    actual_cost = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    country_of_origin = models.CharField(max_length=2, blank=True)
    country_of_supply = models.CharField(max_length=2, blank=True)
    purpose = models.TextField(blank=True)
    required_delivery_date = models.DateField(null=True, blank=True)
    required_permits = models.TextField(blank=True)
    supporting_docs = models.JSONField(default=list, blank=True)
    status = models.CharField(max_length=25, choices=Status.choices, default=Status.DRAFT, db_index=True)
    approval_deadline = models.DateField(null=True, blank=True)
    approval_history = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["company", "number"], name="uniq_import_req_company_number"),
        ]


class ImportRequestLine(CompanyScopedModel):
    import_request = models.ForeignKey(ImportRequest, on_delete=models.CASCADE, related_name="lines")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT)
    sku_snapshot = models.CharField(max_length=80)
    name_snapshot = models.CharField(max_length=255)
    quantity = models.DecimalField(max_digits=18, decimal_places=4, validators=[MinValueValidator(Decimal("0.0001"))])
    unit_price = models.DecimalField(max_digits=18, decimal_places=4, validators=[MinValueValidator(0)])
    line_total = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))


class CustomsClearance(CompanyScopedModel):
    class InspectionStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        PASSED = "passed", "Passed"
        FLAGGED = "flagged", "Flagged"
        RELEASED = "released", "Released"

    import_request = models.ForeignKey(ImportRequest, on_delete=models.SET_NULL, null=True, blank=True, related_name="customs_clearances")
    shipment = models.ForeignKey("shipping.Shipment", on_delete=models.SET_NULL, null=True, blank=True, related_name="customs_clearances")
    declaration_reference = models.CharField(max_length=120, db_index=True)
    declaration_date = models.DateField()
    customs_office = models.CharField(max_length=255)
    declared_value = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    currency = models.CharField(max_length=3, default="USD")
    assessment_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    duties_and_taxes = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    inspection_status = models.CharField(max_length=20, choices=InspectionStatus.choices, default=InspectionStatus.PENDING)
    payment_reference = models.CharField(max_length=120, blank=True)
    clearance_agent = models.ForeignKey("partners.Partner", on_delete=models.SET_NULL, null=True, blank=True, related_name="customs_clearances")
    release_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-declaration_date", "-created_at"]
