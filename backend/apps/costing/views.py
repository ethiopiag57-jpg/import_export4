from decimal import Decimal
from django.db import transaction
from rest_framework import serializers, status
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.models import round_money
from apps.core.viewsets import CompanySerializerMixin, CompanyViewSet
from .models import CostSheet, CostSheetLine, LandedCostAllocation
from .services import calculate_landed_cost


class CostSheetLineSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = CostSheetLine
        fields = ["id", "element_name", "estimated_amount", "actual_amount"]
        read_only_fields = ["id"]


class CostSheetSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    lines = CostSheetLineSerializer(many=True)

    class Meta:
        model = CostSheet
        fields = [
            "id", "title", "quotation", "shipment", "currency", "sales_value",
            "target_margin_pct", "estimated_total_cost", "actual_total_cost",
            "estimated_profit", "estimated_margin_pct", "target_price", "notes",
            "lines", "version", "created_at",
        ]
        read_only_fields = ["id", "estimated_total_cost", "actual_total_cost", "estimated_profit", "estimated_margin_pct", "target_price", "created_at"]

    def _recalc(self, sheet):
        est = sum((l.estimated_amount for l in sheet.lines.all()), Decimal("0.00"))
        act = sum((l.actual_amount for l in sheet.lines.all()), Decimal("0.00"))
        sheet.estimated_total_cost = round_money(est)
        sheet.actual_total_cost = round_money(act)
        sheet.estimated_profit = round_money(sheet.sales_value - est)
        sheet.estimated_margin_pct = round_money((sheet.estimated_profit / sheet.sales_value * Decimal("100")) if sheet.sales_value > 0 else 0)
        denom = Decimal("1") - (sheet.target_margin_pct / Decimal("100"))
        sheet.target_price = round_money(est / denom) if denom > 0 else Decimal("0.00")
        sheet.save(update_fields=["estimated_total_cost", "actual_total_cost", "estimated_profit", "estimated_margin_pct", "target_price"])
        return sheet

    @transaction.atomic
    def create(self, validated_data):
        lines_data = validated_data.pop("lines", [])
        sheet = CostSheet.objects.create(**validated_data)
        for item in lines_data:
            CostSheetLine.objects.create(company=sheet.company, created_by=self.context["request"].user, cost_sheet=sheet, **item)
        return self._recalc(sheet)

    @transaction.atomic
    def update(self, instance, validated_data):
        lines_data = validated_data.pop("lines", None)
        for k, v in validated_data.items():
            setattr(instance, k, v)
        instance.save()
        if lines_data is not None:
            instance.lines.all().delete()
            for item in lines_data:
                CostSheetLine.objects.create(company=instance.company, created_by=self.context["request"].user, cost_sheet=instance, **item)
        return self._recalc(instance)


class CostSheetViewSet(CompanyViewSet):
    queryset = CostSheet.objects.prefetch_related("lines")
    serializer_class = CostSheetSerializer
    allowed_roles = {"company_admin", "export_manager", "merchandiser", "accounts_officer"}


class LandedCostAllocationSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = LandedCostAllocation
        fields = ["id", "shipment", "reference", "currency", "inputs", "result", "total_landed_cost", "created_at"]
        read_only_fields = ["id", "result", "total_landed_cost", "created_at"]


class LandedCostAllocationViewSet(CompanyViewSet):
    queryset = LandedCostAllocation.objects.all()
    serializer_class = LandedCostAllocationSerializer
    allowed_roles = {"company_admin", "accounts_officer", "import_officer", "export_manager"}

    def create(self, request, *args, **kwargs):
        items = request.data.get("items") or []
        charges = request.data.get("charges") or []
        rate = Decimal(str(request.data.get("exchange_rate", "1")))
        res = calculate_landed_cost(items, charges, exchange_rate=rate)
        obj = LandedCostAllocation.objects.create(
            company=request.company,
            created_by=request.user,
            reference=request.data.get("reference", "LC-RUN"),
            currency=request.data.get("currency", request.company.base_currency),
            inputs={"items": items, "charges": charges, "exchange_rate": str(rate)},
            result=res,
            total_landed_cost=Decimal(res["total_landed_cost"]),
        )
        return Response(LandedCostAllocationSerializer(obj).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["post"], url_path="calculate")
    def calculate_only(self, request):
        res = calculate_landed_cost(
            request.data.get("items") or [],
            request.data.get("charges") or [],
            exchange_rate=Decimal(str(request.data.get("exchange_rate", "1"))),
        )
        return Response(res)
