from decimal import Decimal
from django.core.exceptions import PermissionDenied
from django.core.validators import MinValueValidator
from django.db import models

from apps.core.models import CompanyScopedModel


class Warehouse(CompanyScopedModel):
    code = models.CharField(max_length=32)
    name = models.CharField(max_length=255)
    branch = models.ForeignKey("accounts.CompanyBranch", on_delete=models.SET_NULL, null=True, blank=True, related_name="linked_warehouses")
    manager = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="managed_warehouses")
    phone = models.CharField(max_length=64, blank=True)
    capacity_cbm = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0"), validators=[MinValueValidator(0)])
    location = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]
        constraints = [
            models.UniqueConstraint(fields=["company", "code"], name="uniq_warehouse_company_code"),
        ]

    def __str__(self):
        return f"{self.code} - {self.name}"


class WarehouseLocation(CompanyScopedModel):
    """Hierarchical storage locations: Zone -> Rack -> Shelf -> Bin / Dispatch."""

    class LocationType(models.TextChoices):
        ZONE = "zone", "Zone"
        RACK = "rack", "Rack"
        SHELF = "shelf", "Shelf"
        BIN = "bin", "Bin"
        DISPATCH = "dispatch", "Dispatch Area"
        QUARANTINE = "quarantine", "Damaged / Quarantine"

    warehouse = models.ForeignKey(Warehouse, on_delete=models.CASCADE, related_name="locations")
    parent = models.ForeignKey("self", on_delete=models.CASCADE, null=True, blank=True, related_name="children")
    code = models.CharField(max_length=40)
    name = models.CharField(max_length=120)
    location_type = models.CharField(max_length=20, choices=LocationType.choices, default=LocationType.ZONE)
    capacity_cbm = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"), validators=[MinValueValidator(0)])
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["warehouse", "code"]
        constraints = [
            models.UniqueConstraint(fields=["warehouse", "code"], name="uniq_wh_location_code"),
        ]

    def __str__(self):
        return f"{self.warehouse.code}/{self.code} ({self.location_type})"


class Lot(CompanyScopedModel):
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT, related_name="lots")
    warehouse = models.ForeignKey(Warehouse, on_delete=models.PROTECT, related_name="lots")
    lot_number = models.CharField(max_length=80, db_index=True)
    expiry_date = models.DateField(null=True, blank=True)
    origin_country = models.CharField(max_length=2, blank=True)
    unit_cost = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"), validators=[MinValueValidator(0)])
    # EU CBAM emissions data (tonnes CO2e per unit)
    cbam_emissions_per_unit = models.DecimalField(max_digits=14, decimal_places=6, null=True, blank=True)

    class Meta:
        ordering = ["lot_number"]
        constraints = [
            models.UniqueConstraint(fields=["company", "product", "warehouse", "lot_number"], name="uniq_lot_key"),
        ]


class StockMove(CompanyScopedModel):
    """Immutable append-only stock movement ledger."""

    class MoveType(models.TextChoices):
        GOODS_IN_TRANSIT = "goods_in_transit", "Goods in Transit"
        GOODS_RECEIPT = "goods_receipt", "Goods Receipt"
        QUALITY_HOLD = "quality_hold", "Quality Hold"
        HOLD_RELEASE = "hold_release", "Quality Hold Release"
        RESERVATION = "reservation", "Reservation"
        RESERVATION_RELEASE = "reservation_release", "Reservation Release"
        ISSUE = "issue", "Issue / Shipment"
        TRANSFER_OUT = "transfer_out", "Transfer Out"
        TRANSFER_IN = "transfer_in", "Transfer In"
        RETURN = "return", "Return"
        DAMAGE = "damage", "Damage"
        ADJUSTMENT = "adjustment", "Count Adjustment"

    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT, related_name="stock_moves", db_index=True)
    warehouse = models.ForeignKey(Warehouse, on_delete=models.PROTECT, related_name="stock_moves", db_index=True)
    lot = models.ForeignKey(Lot, on_delete=models.PROTECT, null=True, blank=True, related_name="stock_moves")
    move_type = models.CharField(max_length=30, choices=MoveType.choices, db_index=True)
    # Signed delta for on-hand quantity (positive adds, negative removes)
    qty_delta = models.DecimalField(max_digits=18, decimal_places=4)
    unit_cost = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"), validators=[MinValueValidator(0)])
    total_value = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    reference_type = models.CharField(max_length=60, blank=True)
    reference_id = models.CharField(max_length=80, blank=True)
    reason = models.TextField(blank=True)
    move_date = models.DateField(db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["company", "product", "warehouse", "move_type"]),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise PermissionDenied("Stock moves are immutable. Post a reversal or adjustment instead.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionDenied("Stock moves cannot be deleted.")


class StockReservation(CompanyScopedModel):
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT, related_name="reservations")
    warehouse = models.ForeignKey(Warehouse, on_delete=models.PROTECT, related_name="reservations")
    sales_order_line = models.ForeignKey("sales.SalesOrderLine", on_delete=models.PROTECT, related_name="reservations")
    quantity = models.DecimalField(max_digits=18, decimal_places=4, validators=[MinValueValidator(Decimal("0.0001"))])
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]


class StockCount(CompanyScopedModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SUBMITTED = "submitted", "Submitted"
        APPROVED = "approved", "Approved"
        POSTED = "posted", "Posted"

    number = models.CharField(max_length=40, db_index=True)
    warehouse = models.ForeignKey(Warehouse, on_delete=models.PROTECT, related_name="stock_counts")
    count_date = models.DateField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    notes = models.TextField(blank=True)
    approved_by = models.ForeignKey("accounts.User", on_delete=models.PROTECT, null=True, blank=True, related_name="approved_counts")
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class StockCountLine(CompanyScopedModel):
    stock_count = models.ForeignKey(StockCount, on_delete=models.CASCADE, related_name="lines")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT)
    lot = models.ForeignKey(Lot, on_delete=models.PROTECT, null=True, blank=True)
    system_qty = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    counted_qty = models.DecimalField(max_digits=18, decimal_places=4, validators=[MinValueValidator(0)])
    variance_qty = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    reason = models.CharField(max_length=255, blank=True)


class TaxRule(CompanyScopedModel):
    """Dated tax/customs rules with source document and verifier."""

    class TaxType(models.TextChoices):
        CUSTOMS_DUTY = "customs_duty", "Customs Duty"
        EXCISE = "excise", "Excise Tax"
        SURTAX = "surtax", "Surtax"
        SOCIAL_WELFARE = "social_welfare", "Social Welfare Levy"
        VAT = "vat", "VAT"
        WITHHOLDING = "withholding", "Withholding Tax"

    country_code = models.CharField(max_length=2, default="ET", db_index=True)
    tax_type = models.CharField(max_length=30, choices=TaxType.choices, db_index=True)
    hs_code_prefix = models.CharField(max_length=20, blank=True, db_index=True)
    rate_pct = models.DecimalField(max_digits=7, decimal_places=4, validators=[MinValueValidator(0)])
    base_formula = models.CharField(max_length=80, default="cif")
    is_recoverable = models.BooleanField(default=False)
    start_date = models.DateField(db_index=True)
    end_date = models.DateField(null=True, blank=True)
    source_document = models.CharField(max_length=255)
    verified_by = models.CharField(max_length=255, blank=True)
    notes = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["country_code", "tax_type", "-start_date"]


class TradeLot(CompanyScopedModel):
    """Compliance trace lot (EUDR coffee / CBAM covered goods)."""

    lot = models.OneToOneField(Lot, on_delete=models.CASCADE, related_name="trade_lot")
    commodity = models.CharField(max_length=120)
    origin_region = models.CharField(max_length=255, blank=True)
    eudr_compliant = models.BooleanField(default=False)
    cbam_installation = models.CharField(max_length=255, blank=True)
    cbam_total_emissions_tco2 = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True)
    evidence_notes = models.TextField(blank=True)


class PlotEvidence(CompanyScopedModel):
    """Farm/plot geolocation evidence linked to a TradeLot for EUDR."""

    trade_lot = models.ForeignKey(TradeLot, on_delete=models.CASCADE, related_name="plot_evidences")
    producer_name = models.CharField(max_length=255)
    plot_reference = models.CharField(max_length=120)
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    area_hectares = models.DecimalField(max_digits=12, decimal_places=4, default=Decimal("0"))
    geojson = models.JSONField(default=dict, blank=True)
    harvest_date = models.DateField(null=True, blank=True)
    verified = models.BooleanField(default=False)

    class Meta:
        ordering = ["plot_reference"]
