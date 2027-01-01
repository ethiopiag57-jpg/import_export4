from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.audit.services import log_action
from apps.catalog.models import Product
from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import APPROVER_ROLES, has_role
from apps.core.viewsets import CompanySerializerMixin, CompanyViewSet
from apps.documents.services import next_number
from .models import Lot, PlotEvidence, StockCount, StockCountLine, StockMove, TaxRule, TradeLot, Warehouse
from .services import calculate_import_tax, get_bulk_stock_balances, get_stock_balance, post_stock_count, record_stock_move


class WarehouseSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = Warehouse
        fields = ["id", "code", "name", "location", "is_active", "version", "created_at"]
        read_only_fields = ["id", "created_at"]


class WarehouseViewSet(CompanyViewSet):
    queryset = Warehouse.objects.all()
    serializer_class = WarehouseSerializer
    allowed_roles = {"company_admin", "export_manager", "import_officer"}
    search_fields = ["code", "name"]


class LotSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    product_sku = serializers.CharField(source="product.sku", read_only=True)
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)

    class Meta:
        model = Lot
        fields = [
            "id", "product", "product_sku", "warehouse", "warehouse_code",
            "lot_number", "expiry_date", "origin_country", "unit_cost",
            "cbam_emissions_per_unit", "version", "created_at",
        ]
        read_only_fields = ["id", "product_sku", "warehouse_code", "created_at"]

    def validate_product(self, value):
        return self.validate_same_company(value, "product")

    def validate_warehouse(self, value):
        return self.validate_same_company(value, "warehouse")


class LotViewSet(CompanyViewSet):
    queryset = Lot.objects.select_related("product", "warehouse")
    serializer_class = LotSerializer
    allowed_roles = {"company_admin", "export_manager", "import_officer", "documentation_officer"}
    filterset_fields = ["product", "warehouse", "origin_country"]
    search_fields = ["lot_number", "product__sku"]


class StockMoveSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    product_sku = serializers.CharField(source="product.sku", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)

    class Meta:
        model = StockMove
        fields = [
            "id", "product", "product_sku", "product_name", "warehouse", "warehouse_code",
            "lot", "move_type", "qty_delta", "unit_cost", "total_value",
            "reference_type", "reference_id", "reason", "move_date", "created_at",
        ]
        read_only_fields = ["id", "product_sku", "product_name", "warehouse_code", "total_value", "created_at"]

    def validate_product(self, value):
        return self.validate_same_company(value, "product")

    def validate_warehouse(self, value):
        return self.validate_same_company(value, "warehouse")

    def validate_lot(self, value):
        return self.validate_same_company(value, "lot")


class StockMoveViewSet(CompanyViewSet):
    queryset = StockMove.objects.select_related("product", "warehouse", "lot")
    serializer_class = StockMoveSerializer
    allowed_roles = {"company_admin", "export_manager", "import_officer", "documentation_officer"}
    filterset_fields = ["product", "warehouse", "move_type"]
    search_fields = ["product__sku", "reference_id", "reason"]
    http_method_names = ["get", "post"]  # Immutable ledger — no PUT/PATCH/DELETE

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        move = record_stock_move(
            company=request.company,
            user=request.user,
            product=d["product"],
            warehouse=d["warehouse"],
            lot=d.get("lot"),
            move_type=d["move_type"],
            qty_delta=d["qty_delta"],
            unit_cost=d.get("unit_cost"),
            reference_type=d.get("reference_type", "manual"),
            reference_id=d.get("reference_id", ""),
            reason=d.get("reason", ""),
            move_date=d.get("move_date"),
        )
        return Response(StockMoveSerializer(move).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["get"], url_path="balances")
    def balances(self, request):
        company = request.company
        products = list(Product.objects.filter(company=company, is_active=True)[:200])
        bal_map = get_bulk_stock_balances(company, products)
        rows = []
        for p in products:
            bal = bal_map[p.id]
            reorder_pt = p.avg_daily_use * Decimal(p.lead_time_days) + p.safety_stock
            rows.append({
                "product_id": str(p.id),
                "sku": p.sku,
                "name": p.name,
                "unit": p.unit,
                "on_hand": str(bal["on_hand"]),
                "reserved": str(bal["reserved"]),
                "on_hold": str(bal["on_hold"]),
                "available": str(bal["available"]),
                "weighted_avg_cost": str(bal["weighted_avg_cost"]),
                "stock_value": str(bal["stock_value"]),
                "reorder_point": str(reorder_pt),
                "needs_reorder": bool(reorder_pt > 0 and bal["available"] <= reorder_pt),
            })
        return Response(rows)

    @action(detail=False, methods=["post"], url_path="transfer")
    def transfer(self, request):
        product = Product.objects.filter(company=request.company, pk=request.data.get("product")).first()
        from_wh = Warehouse.objects.filter(company=request.company, pk=request.data.get("from_warehouse")).first()
        to_wh = Warehouse.objects.filter(company=request.company, pk=request.data.get("to_warehouse")).first()
        qty = Decimal(str(request.data.get("quantity", "0")))
        if not product or not from_wh or not to_wh or from_wh.id == to_wh.id or qty <= 0:
            raise BusinessRuleError("Provide valid product, different warehouses, and positive quantity.")
        with transaction.atomic():
            bal = get_stock_balance(request.company, product, from_wh)
            out_m = record_stock_move(
                request.company, request.user, product, from_wh,
                StockMove.MoveType.TRANSFER_OUT, -qty, unit_cost=bal["weighted_avg_cost"],
                reference_type="transfer", reference_id=to_wh.code, reason=request.data.get("reason", ""),
            )
            in_m = record_stock_move(
                request.company, request.user, product, to_wh,
                StockMove.MoveType.TRANSFER_IN, qty, unit_cost=bal["weighted_avg_cost"],
                reference_type="transfer", reference_id=from_wh.code, reason=request.data.get("reason", ""),
            )
        return Response({"transfer_out_id": str(out_m.id), "transfer_in_id": str(in_m.id)}, status=201)


class StockCountLineSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    product_sku = serializers.CharField(source="product.sku", read_only=True)

    class Meta:
        model = StockCountLine
        fields = ["id", "product", "product_sku", "lot", "system_qty", "counted_qty", "variance_qty", "reason"]
        read_only_fields = ["id", "product_sku", "system_qty", "variance_qty"]

    def validate_product(self, value):
        return self.validate_same_company(value, "product")


class StockCountSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    lines = StockCountLineSerializer(many=True)
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)

    class Meta:
        model = StockCount
        fields = ["id", "number", "warehouse", "warehouse_code", "count_date", "status", "notes", "lines", "version", "created_at"]
        read_only_fields = ["id", "number", "warehouse_code", "status", "created_at"]

    def validate_warehouse(self, value):
        return self.validate_same_company(value, "warehouse")

    @transaction.atomic
    def create(self, validated_data):
        lines_data = validated_data.pop("lines", [])
        count = StockCount.objects.create(**validated_data, number=next_number(validated_data["company"], "SC", timezone.now().year))
        for item in lines_data:
            bal = get_stock_balance(count.company, item["product"], count.warehouse)
            sys_qty = bal["on_hand"]
            variance = item["counted_qty"] - sys_qty
            StockCountLine.objects.create(
                company=count.company,
                created_by=self.context["request"].user,
                stock_count=count,
                product=item["product"],
                lot=item.get("lot"),
                system_qty=sys_qty,
                counted_qty=item["counted_qty"],
                variance_qty=variance,
                reason=item.get("reason", ""),
            )
        return count


class StockCountViewSet(CompanyViewSet):
    queryset = StockCount.objects.select_related("warehouse").prefetch_related("lines__product")
    serializer_class = StockCountSerializer
    allowed_roles = {"company_admin", "export_manager", "import_officer"}

    @action(detail=True, methods=["post"], url_path="approve")
    def approve(self, request, pk=None):
        if not has_role(request.user, APPROVER_ROLES):
            return Response({"code": "permission_denied", "message": "Manager or admin required.", "fields": {}}, status=403)
        sc = self.get_object()
        if sc.status not in {StockCount.Status.DRAFT, StockCount.Status.SUBMITTED}:
            raise BusinessRuleError("Stock count cannot be approved in this state.")
        sc.status = StockCount.Status.APPROVED
        sc.approved_by = request.user
        sc.approved_at = timezone.now()
        sc.save(update_fields=["status", "approved_by", "approved_at"])
        log_action(request.company, request.user, "stock_count.approved", "stock_count", sc.id)
        return Response(StockCountSerializer(sc).data)

    @action(detail=True, methods=["post"], url_path="post")
    def post_count(self, request, pk=None):
        if not has_role(request.user, APPROVER_ROLES):
            return Response({"code": "permission_denied", "message": "Manager or admin required.", "fields": {}}, status=403)
        sc = self.get_object()
        moves = post_stock_count(sc, request.user)
        return Response({"status": sc.status, "adjustments_posted": len(moves)})


class TaxRuleSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = TaxRule
        fields = [
            "id", "country_code", "tax_type", "hs_code_prefix", "rate_pct",
            "base_formula", "is_recoverable", "start_date", "end_date",
            "source_document", "verified_by", "notes", "is_active", "version",
        ]
        read_only_fields = ["id"]


class TaxRuleViewSet(CompanyViewSet):
    queryset = TaxRule.objects.all()
    serializer_class = TaxRuleSerializer
    allowed_roles = {"company_admin", "accounts_officer", "export_manager"}
    filterset_fields = ["country_code", "tax_type", "is_active"]
    search_fields = ["hs_code_prefix", "source_document"]

    @action(detail=False, methods=["post"], url_path="estimate")
    def estimate(self, request):
        cif = Decimal(str(request.data.get("cif_value", "0")))
        if cif <= 0:
            raise BusinessRuleError("CIF value must be greater than zero.")
        duty_ov = request.data.get("duty_rate_override")
        excise_ov = request.data.get("excise_rate_override")
        result = calculate_import_tax(
            company=request.company,
            cif_value=cif,
            country_code=request.data.get("country_code", "ET"),
            hs_code=request.data.get("hs_code", ""),
            duty_rate_override=Decimal(str(duty_ov)) if duty_ov not in (None, "") else None,
            excise_rate_override=Decimal(str(excise_ov)) if excise_ov not in (None, "") else None,
            apply_surtax=request.data.get("apply_surtax"),
            override_reason=request.data.get("override_reason", ""),
        )
        return Response(result)


class PlotEvidenceSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = PlotEvidence
        fields = ["id", "trade_lot", "producer_name", "plot_reference", "latitude", "longitude", "area_hectares", "geojson", "harvest_date", "verified"]
        read_only_fields = ["id"]


class TradeLotSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    plot_evidences = PlotEvidenceSerializer(many=True, read_only=True)

    class Meta:
        model = TradeLot
        fields = ["id", "lot", "commodity", "origin_region", "eudr_compliant", "cbam_installation", "cbam_total_emissions_tco2", "evidence_notes", "plot_evidences"]
        read_only_fields = ["id", "plot_evidences"]

    def validate_lot(self, value):
        return self.validate_same_company(value, "lot")


class TradeLotViewSet(CompanyViewSet):
    queryset = TradeLot.objects.select_related("lot").prefetch_related("plot_evidences")
    serializer_class = TradeLotSerializer
    allowed_roles = {"company_admin", "export_manager", "documentation_officer", "import_officer"}


class PlotEvidenceViewSet(CompanyViewSet):
    queryset = PlotEvidence.objects.select_related("trade_lot")
    serializer_class = PlotEvidenceSerializer
    allowed_roles = {"company_admin", "export_manager", "documentation_officer", "import_officer"}
