from decimal import Decimal
from django.core.validators import MinValueValidator
from django.db import models

from apps.core.models import CompanyScopedModel, DocumentStatus, Incoterms2020


class CostCode(CompanyScopedModel):
    class Group(models.TextChoices):
        ORIGIN = "origin", "Origin"
        MAIN_FREIGHT = "main_freight", "Main Freight"
        INSURANCE = "insurance", "Insurance"
        PORT_CORRIDOR = "port_corridor", "Port and Corridor"
        CUSTOMS = "customs", "Customs"
        SERVICE = "service", "Service"
        BANK = "bank", "Bank"
        DELAY = "delay", "Delay (Demurrage/Detention)"
        MISC = "misc", "Miscellaneous"
        SELLING = "selling", "Selling"

    class SplitMethod(models.TextChoices):
        VALUE = "value", "Value"
        WEIGHT = "weight", "Weight"
        CBM = "cbm", "CBM"
        CONTAINER = "container", "Container"
        PER_SHIPMENT = "per_shipment", "Per Shipment"
        NONE = "none", "Not Split (Expense)"

    code = models.CharField(max_length=32)
    name = models.CharField(max_length=255)
    group = models.CharField(max_length=30, choices=Group.choices)
    split_method = models.CharField(max_length=20, choices=SplitMethod.choices, default=SplitMethod.VALUE)
    capitalize_to_stock = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["group", "code"]
        constraints = [
            models.UniqueConstraint(fields=["company", "code"], name="uniq_cost_code_company"),
        ]


class FreightRate(CompanyScopedModel):
    class Mode(models.TextChoices):
        AIR = "air", "Air"
        SEA_LCL = "sea_lcl", "Sea LCL"
        SEA_FCL = "sea_fcl", "Sea FCL"
        ROAD = "road", "Road"

    mode = models.CharField(max_length=20, choices=Mode.choices)
    origin_port = models.CharField(max_length=120)
    destination_port = models.CharField(max_length=120)
    currency = models.CharField(max_length=3, default="USD")
    rate_per_unit = models.DecimalField(max_digits=18, decimal_places=4, validators=[MinValueValidator(0)])
    minimum_charge = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0"))
    volumetric_divisor = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("6000.00"))
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)


class FreeTimeRule(CompanyScopedModel):
    carrier_or_port = models.CharField(max_length=120)
    charge_type = models.CharField(max_length=20, choices=[("demurrage", "Demurrage"), ("detention", "Detention")], default="demurrage")
    free_days = models.PositiveIntegerField(default=10)
    tiers = models.JSONField(default=list, help_text="List of {from_day, to_day, rate_per_day}")
    currency = models.CharField(max_length=3, default="USD")


class Shipment(CompanyScopedModel):
    class Mode(models.TextChoices):
        SEA_FCL = "sea_fcl", "Sea FCL"
        SEA_LCL = "sea_lcl", "Sea LCL"
        AIR = "air", "Air"
        ROAD = "road", "Road"

    class Status(models.TextChoices):
        PLANNED = "planned", "Planned"
        BOOKED = "booked", "Booked"
        CLEARED = "cleared", "Cleared"
        DEPARTED = "departed", "Departed"
        ARRIVED = "arrived", "Arrived"
        DELIVERED = "delivered", "Delivered"
        CLOSED = "closed", "Closed"

    number = models.CharField(max_length=40, db_index=True)
    direction = models.CharField(max_length=10, choices=[("export", "Export"), ("import", "Import")], default="export")
    sales_order = models.ForeignKey("sales.SalesOrder", on_delete=models.PROTECT, null=True, blank=True, related_name="shipments")
    purchase_order = models.ForeignKey("purchasing.PurchaseOrder", on_delete=models.PROTECT, null=True, blank=True, related_name="shipments")
    cnf_agent = models.ForeignKey("partners.Partner", on_delete=models.PROTECT, null=True, blank=True, related_name="cnf_shipments")
    mode = models.CharField(max_length=20, choices=Mode.choices, default=Mode.SEA_FCL)
    vessel_or_flight = models.CharField(max_length=120, blank=True)
    voyage = models.CharField(max_length=80, blank=True)
    port_of_loading = models.CharField(max_length=120, blank=True)
    port_of_discharge = models.CharField(max_length=120, blank=True)
    transit_corridor = models.CharField(max_length=120, blank=True, help_text="e.g. Djibouti transit")
    bl_or_awb_number = models.CharField(max_length=120, blank=True)
    single_window_ref = models.CharField(max_length=120, blank=True)
    etd = models.DateField(null=True, blank=True)
    eta = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PLANNED, db_index=True)
    timeline = models.JSONField(default=list, blank=True)
    free_days = models.PositiveIntegerField(default=10)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["company", "number"], name="uniq_shipment_company_number"),
        ]


class ShipmentContainer(CompanyScopedModel):
    shipment = models.ForeignKey(Shipment, on_delete=models.CASCADE, related_name="containers")
    container_no = models.CharField(max_length=40)
    seal_no = models.CharField(max_length=40, blank=True)
    container_type = models.CharField(max_length=20, default="40HC")
    gross_weight_kg = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0"))


class ShipmentLine(CompanyScopedModel):
    shipment = models.ForeignKey(Shipment, on_delete=models.CASCADE, related_name="lines")
    order_line = models.ForeignKey("sales.SalesOrderLine", on_delete=models.PROTECT, null=True, blank=True, related_name="shipment_lines")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT)
    quantity = models.DecimalField(max_digits=18, decimal_places=4, validators=[MinValueValidator(Decimal("0.0001"))])
    cartons = models.PositiveIntegerField(default=0)
    net_weight_kg = models.DecimalField(max_digits=14, decimal_places=4, default=Decimal("0"))
    gross_weight_kg = models.DecimalField(max_digits=14, decimal_places=4, default=Decimal("0"))
    cbm = models.DecimalField(max_digits=14, decimal_places=6, default=Decimal("0"))


class ShipmentCharge(CompanyScopedModel):
    shipment = models.ForeignKey(Shipment, on_delete=models.CASCADE, related_name="charges")
    cost_code = models.ForeignKey(CostCode, on_delete=models.PROTECT, related_name="shipment_charges")
    description = models.CharField(max_length=255)
    currency = models.CharField(max_length=3, default="USD")
    estimated_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    actual_amount = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    exchange_rate = models.DecimalField(max_digits=18, decimal_places=6, default=Decimal("1.000000"))
    in_stock_cost = models.BooleanField(default=True)
    approved = models.BooleanField(default=False)
    misc_reason = models.TextField(blank=True)


class CommercialInvoice(CompanyScopedModel):
    number = models.CharField(max_length=40, db_index=True)
    revision = models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=20, choices=DocumentStatus.choices, default=DocumentStatus.DRAFT, db_index=True)
    shipment = models.ForeignKey(Shipment, on_delete=models.PROTECT, related_name="invoices")
    buyer = models.ForeignKey("partners.Partner", on_delete=models.PROTECT, related_name="commercial_invoices")
    buyer_name_snapshot = models.CharField(max_length=255)
    buyer_address_snapshot = models.TextField(blank=True)
    lc = models.ForeignKey("finance.LetterOfCredit", on_delete=models.PROTECT, null=True, blank=True, related_name="invoices")
    invoice_date = models.DateField(db_index=True)
    due_date = models.DateField(null=True, blank=True, db_index=True)
    currency = models.CharField(max_length=3, default="USD")
    exchange_rate = models.DecimalField(max_digits=18, decimal_places=6, default=Decimal("1.000000"))
    incoterm = models.CharField(max_length=3, choices=Incoterms2020.choices, default=Incoterms2020.FOB)
    subtotal = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    discount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    freight = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    insurance = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    other_charges = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    grand_total = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    amount_in_words = models.TextField(blank=True)
    issued_pdf_key = models.CharField(max_length=255, blank=True)
    verification_code = models.CharField(max_length=64, blank=True, db_index=True)
    notes = models.TextField(blank=True)
    cancel_reason = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["company", "number", "revision"], name="uniq_ci_num_rev"),
        ]


class CommercialInvoiceLine(CompanyScopedModel):
    invoice = models.ForeignKey(CommercialInvoice, on_delete=models.CASCADE, related_name="lines")
    order_line = models.ForeignKey("sales.SalesOrderLine", on_delete=models.PROTECT, null=True, blank=True, related_name="invoice_lines")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT)
    sku_snapshot = models.CharField(max_length=80)
    name_snapshot = models.CharField(max_length=255)
    hs_code_snapshot = models.CharField(max_length=20, blank=True)
    unit_snapshot = models.CharField(max_length=32, default="PCS")
    quantity = models.DecimalField(max_digits=18, decimal_places=4, validators=[MinValueValidator(Decimal("0.0001"))])
    unit_price = models.DecimalField(max_digits=18, decimal_places=4, validators=[MinValueValidator(0)])
    line_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))


class PackingList(CompanyScopedModel):
    number = models.CharField(max_length=40, db_index=True)
    status = models.CharField(max_length=20, choices=DocumentStatus.choices, default=DocumentStatus.DRAFT)
    shipment = models.ForeignKey(Shipment, on_delete=models.PROTECT, related_name="packing_lists")
    total_cartons = models.PositiveIntegerField(default=0)
    total_net_wt = models.DecimalField(max_digits=14, decimal_places=4, default=Decimal("0"))
    total_gross_wt = models.DecimalField(max_digits=14, decimal_places=4, default=Decimal("0"))
    total_cbm = models.DecimalField(max_digits=14, decimal_places=6, default=Decimal("0"))
    shipping_marks = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]


class PackingListLine(CompanyScopedModel):
    packing_list = models.ForeignKey(PackingList, on_delete=models.CASCADE, related_name="lines")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT)
    description_snapshot = models.CharField(max_length=255)
    carton_range = models.CharField(max_length=60, blank=True)
    cartons = models.PositiveIntegerField(default=1)
    qty_per_carton = models.DecimalField(max_digits=14, decimal_places=4, default=Decimal("1"))
    net_wt_per_carton = models.DecimalField(max_digits=14, decimal_places=4, default=Decimal("0"))
    gross_wt_per_carton = models.DecimalField(max_digits=14, decimal_places=4, default=Decimal("0"))
    cbm_per_carton = models.DecimalField(max_digits=14, decimal_places=6, default=Decimal("0"))
    total_net_wt = models.DecimalField(max_digits=14, decimal_places=4, default=Decimal("0"))
    total_gross_wt = models.DecimalField(max_digits=14, decimal_places=4, default=Decimal("0"))
    total_cbm = models.DecimalField(max_digits=14, decimal_places=6, default=Decimal("0"))
    marks = models.CharField(max_length=255, blank=True)


class OriginCertificate(CompanyScopedModel):
    shipment = models.ForeignKey(Shipment, on_delete=models.PROTECT, related_name="origin_certificates")
    cert_type = models.CharField(max_length=60, default="Certificate of Origin")
    issuing_body = models.CharField(max_length=255)
    certificate_number = models.CharField(max_length=80, blank=True)
    issue_date = models.DateField(null=True, blank=True)
    origin_country = models.CharField(max_length=2, default="ET")
    destination_country = models.CharField(max_length=2, blank=True)
    status = models.CharField(max_length=20, choices=DocumentStatus.choices, default=DocumentStatus.DRAFT)
    data_payload = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]
