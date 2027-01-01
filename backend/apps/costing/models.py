from decimal import Decimal
from django.core.validators import MinValueValidator
from django.db import models

from apps.core.models import CompanyScopedModel


class CostSheet(CompanyScopedModel):
    """Export costing sheet (estimate vs actual + target margin pricing)."""

    title = models.CharField(max_length=255)
    quotation = models.ForeignKey("sales.Quotation", on_delete=models.PROTECT, null=True, blank=True, related_name="cost_sheets")
    shipment = models.ForeignKey("shipping.Shipment", on_delete=models.PROTECT, null=True, blank=True, related_name="cost_sheets")
    currency = models.CharField(max_length=3, default="USD")
    sales_value = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    target_margin_pct = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("15.00"))
    estimated_total_cost = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    actual_total_cost = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    estimated_profit = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    estimated_margin_pct = models.DecimalField(max_digits=7, decimal_places=2, default=Decimal("0.00"))
    target_price = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]


class CostSheetLine(CompanyScopedModel):
    cost_sheet = models.ForeignKey(CostSheet, on_delete=models.CASCADE, related_name="lines")
    element_name = models.CharField(max_length=120)
    estimated_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"), validators=[MinValueValidator(0)])
    actual_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"), validators=[MinValueValidator(0)])


class LandedCostAllocation(CompanyScopedModel):
    """Persisted landed cost run for an import shipment (reconciles rounding differences)."""

    shipment = models.ForeignKey("shipping.Shipment", on_delete=models.PROTECT, null=True, blank=True, related_name="landed_cost_runs")
    reference = models.CharField(max_length=80)
    currency = models.CharField(max_length=3, default="ETB")
    inputs = models.JSONField(default=dict)
    result = models.JSONField(default=dict)
    total_landed_cost = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))

    class Meta:
        ordering = ["-created_at"]
