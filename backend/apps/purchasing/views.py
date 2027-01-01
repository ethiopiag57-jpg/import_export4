from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.audit.services import emit_event, log_action
from apps.core.exceptions import BusinessRuleError
from apps.core.models import DocumentStatus, round_money
from apps.core.permissions import APPROVER_ROLES, ROLE_COMPANY_ADMIN, has_role
from apps.core.viewsets import CompanySerializerMixin, CompanyViewSet
from apps.documents.services import next_number
from apps.inventory.models import Lot, StockMove
from apps.inventory.services import record_stock_move
from .models import GoodsReceipt, GoodsReceiptLine, PurchaseOrder, PurchaseOrderLine, SupplierOffer, SupplierOfferLine


class SupplierOfferLineSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = SupplierOfferLine
        fields = ["id", "product", "sku_snapshot", "name_snapshot", "quantity", "unit_price", "line_amount"]
        read_only_fields = ["id", "sku_snapshot", "name_snapshot", "line_amount"]

    def validate_product(self, value):
        return self.validate_same_company(value, "product")


class SupplierOfferSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    lines = SupplierOfferLineSerializer(many=True)

    class Meta:
        model = SupplierOffer
        fields = [
            "id", "reference", "supplier", "supplier_name_snapshot", "date", "valid_until",
            "currency", "incoterm", "lead_time_days", "payment_terms", "total_amount",
            "selected", "notes", "lines", "version", "created_at",
        ]
        read_only_fields = ["id", "reference", "supplier_name_snapshot", "total_amount", "created_at"]

    def validate_supplier(self, value):
        return self.validate_same_company(value, "supplier")

    @transaction.atomic
    def create(self, validated_data):
        lines_data = validated_data.pop("lines", [])
        offer = SupplierOffer.objects.create(
            **validated_data,
            reference=next_number(validated_data["company"], "SOF", timezone.now().year),
            supplier_name_snapshot=validated_data["supplier"].name,
        )
        total = Decimal("0.00")
        for item in lines_data:
            p = item["product"]
            amt = round_money(item["quantity"] * item["unit_price"])
            total += amt
            SupplierOfferLine.objects.create(
                company=offer.company,
                created_by=self.context["request"].user,
                offer=offer,
                product=p,
                sku_snapshot=p.sku,
                name_snapshot=p.name,
                quantity=item["quantity"],
                unit_price=item["unit_price"],
                line_amount=amt,
            )
        offer.total_amount = round_money(total)
        offer.save(update_fields=["total_amount"])
        return offer


class SupplierOfferViewSet(CompanyViewSet):
    queryset = SupplierOffer.objects.select_related("supplier").prefetch_related("lines")
    serializer_class = SupplierOfferSerializer
    allowed_roles = {"company_admin", "export_manager", "import_officer"}
    filterset_fields = ["supplier", "selected", "currency"]


class PurchaseOrderLineSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    remaining_qty = serializers.DecimalField(max_digits=18, decimal_places=4, read_only=True)

    class Meta:
        model = PurchaseOrderLine
        fields = [
            "id", "product", "sku_snapshot", "name_snapshot", "hs_code_snapshot",
            "unit_snapshot", "quantity", "received_qty", "remaining_qty", "unit_price", "line_amount",
        ]
        read_only_fields = ["id", "sku_snapshot", "name_snapshot", "hs_code_snapshot", "unit_snapshot", "received_qty", "remaining_qty", "line_amount"]

    def validate_product(self, value):
        return self.validate_same_company(value, "product")


class PurchaseOrderSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    lines = PurchaseOrderLineSerializer(many=True)

    class Meta:
        model = PurchaseOrder
        fields = [
            "id", "number", "revision", "status", "supplier", "supplier_name_snapshot",
            "offer", "date", "expected_date", "currency", "exchange_rate", "incoterm",
            "payment_terms", "subtotal", "freight", "insurance", "grand_total", "notes",
            "lines", "version", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "number", "revision", "status", "supplier_name_snapshot", "subtotal", "grand_total", "created_at", "updated_at"]

    def validate_supplier(self, value):
        return self.validate_same_company(value, "supplier")

    @transaction.atomic
    def create(self, validated_data):
        lines_data = validated_data.pop("lines", [])
        if not lines_data:
            raise serializers.ValidationError({"lines": ["Add at least one purchase order line."]})
        po = PurchaseOrder.objects.create(
            **validated_data,
            number=next_number(validated_data["company"], "PO", timezone.now().year),
            supplier_name_snapshot=validated_data["supplier"].name,
        )
        subtotal = Decimal("0.00")
        for item in lines_data:
            p = item["product"]
            amt = round_money(item["quantity"] * item["unit_price"])
            subtotal += amt
            PurchaseOrderLine.objects.create(
                company=po.company,
                created_by=self.context["request"].user,
                purchase_order=po,
                product=p,
                sku_snapshot=p.sku,
                name_snapshot=p.name,
                hs_code_snapshot=p.hs_code,
                unit_snapshot=p.unit,
                quantity=item["quantity"],
                unit_price=item["unit_price"],
                line_amount=amt,
            )
        po.subtotal = round_money(subtotal)
        po.grand_total = round_money(po.subtotal + po.freight + po.insurance)
        po.save(update_fields=["subtotal", "grand_total"])
        return po


class PurchaseOrderViewSet(CompanyViewSet):
    queryset = PurchaseOrder.objects.select_related("supplier").prefetch_related("lines")
    serializer_class = PurchaseOrderSerializer
    allowed_roles = {"company_admin", "export_manager", "import_officer"}
    filterset_fields = ["status", "supplier", "currency"]
    search_fields = ["number", "supplier_name_snapshot"]

    @action(detail=True, methods=["post"], url_path="submit")
    def submit(self, request, pk=None):
        po = self.get_object()
        if po.status != DocumentStatus.DRAFT:
            raise BusinessRuleError("Only draft purchase orders can be submitted.")
        po.status = DocumentStatus.SUBMITTED
        po.save(update_fields=["status"])
        return Response(PurchaseOrderSerializer(po).data)

    @action(detail=True, methods=["post"], url_path="approve")
    def approve(self, request, pk=None):
        po = self.get_object()
        if po.status != DocumentStatus.SUBMITTED:
            raise BusinessRuleError("Only submitted purchase orders can be approved.")
        if po.grand_total > request.company.po_approval_limit:
            if not has_role(request.user, {ROLE_COMPANY_ADMIN}):
                return Response(
                    {"code": "permission_denied", "message": f"PO exceeds approval limit ({request.company.po_approval_limit}); company admin approval required.", "fields": {}},
                    status=403,
                )
        elif not has_role(request.user, APPROVER_ROLES):
            return Response({"code": "permission_denied", "message": "Manager or admin required to approve PO.", "fields": {}}, status=403)
        po.status = DocumentStatus.APPROVED
        po.approved_by = request.user
        po.approved_at = timezone.now()
        po.save(update_fields=["status", "approved_by", "approved_at"])
        log_action(request.company, request.user, "po.approved", "purchase_order", po.id, after={"grand_total": str(po.grand_total)})
        emit_event(request.company, "po.approved", f"po.approved:{po.id}", {"po_id": str(po.id)})
        return Response(PurchaseOrderSerializer(po).data)


class GoodsReceiptLineSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    product_sku = serializers.CharField(source="po_line.sku_snapshot", read_only=True)

    class Meta:
        model = GoodsReceiptLine
        fields = ["id", "po_line", "product_sku", "lot_number", "received_qty", "shortage_qty", "damage_qty", "notes"]
        read_only_fields = ["id", "product_sku"]

    def validate_po_line(self, value):
        return self.validate_same_company(value, "po_line")


class GoodsReceiptSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    lines = GoodsReceiptLineSerializer(many=True)
    po_number = serializers.CharField(source="purchase_order.number", read_only=True)
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)

    class Meta:
        model = GoodsReceipt
        fields = ["id", "number", "purchase_order", "po_number", "warehouse", "warehouse_code", "receipt_date", "status", "notes", "lines", "version", "created_at"]
        read_only_fields = ["id", "number", "po_number", "warehouse_code", "status", "created_at"]

    def validate_purchase_order(self, value):
        return self.validate_same_company(value, "purchase_order")

    def validate_warehouse(self, value):
        return self.validate_same_company(value, "warehouse")

    @transaction.atomic
    def create(self, validated_data):
        lines_data = validated_data.pop("lines", [])
        if not lines_data:
            raise serializers.ValidationError({"lines": ["Add at least one receipt line."]})
        po = validated_data["purchase_order"]
        if po.status not in {DocumentStatus.APPROVED, DocumentStatus.ISSUED}:
            raise BusinessRuleError("Goods can only be received against an approved or issued purchase order.")
        grn = GoodsReceipt.objects.create(**validated_data, number=next_number(validated_data["company"], "GRN", timezone.now().year))
        for item in lines_data:
            GoodsReceiptLine.objects.create(
                company=grn.company,
                created_by=self.context["request"].user,
                receipt=grn,
                **item,
            )
        return grn


class GoodsReceiptViewSet(CompanyViewSet):
    queryset = GoodsReceipt.objects.select_related("purchase_order", "warehouse").prefetch_related("lines__po_line")
    serializer_class = GoodsReceiptSerializer
    allowed_roles = {"company_admin", "export_manager", "import_officer"}

    @action(detail=True, methods=["post"], url_path="post")
    def post_receipt(self, request, pk=None):
        grn = self.get_object()
        if grn.status == GoodsReceipt.Status.POSTED:
            raise BusinessRuleError("Goods receipt is already posted.")
        with transaction.atomic():
            for line in grn.lines.select_related("po_line", "po_line__product"):
                po_line = PurchaseOrderLine.objects.select_for_update().get(pk=line.po_line_id)
                if po_line.received_qty + line.received_qty > po_line.quantity:
                    raise BusinessRuleError(f"Receipt exceeds remaining PO quantity for {po_line.sku_snapshot}.")
                lot = None
                if line.lot_number:
                    lot, _ = Lot.objects.get_or_create(
                        company=grn.company,
                        product=po_line.product,
                        warehouse=grn.warehouse,
                        lot_number=line.lot_number,
                        defaults={"created_by": request.user, "unit_cost": po_line.unit_price * grn.purchase_order.exchange_rate},
                    )
                local_unit_cost = po_line.unit_price * grn.purchase_order.exchange_rate
                record_stock_move(
                    company=grn.company,
                    user=request.user,
                    product=po_line.product,
                    warehouse=grn.warehouse,
                    lot=lot,
                    move_type=StockMove.MoveType.GOODS_RECEIPT,
                    qty_delta=line.received_qty,
                    unit_cost=local_unit_cost,
                    reference_type="goods_receipt",
                    reference_id=grn.id,
                    reason=f"GRN {grn.number} for PO {grn.purchase_order.number}",
                    move_date=grn.receipt_date,
                )
                po_line.received_qty += line.received_qty
                po_line.save(update_fields=["received_qty"])
            grn.status = GoodsReceipt.Status.POSTED
            grn.save(update_fields=["status"])
            log_action(request.company, request.user, "grn.posted", "goods_receipt", grn.id)
        return Response(GoodsReceiptSerializer(grn).data)
