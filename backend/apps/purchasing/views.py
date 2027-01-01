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
from .models import (
    GoodsReceipt,
    GoodsReceiptLine,
    PurchaseOrder,
    PurchaseOrderLine,
    PurchaseRequest,
    PurchaseRequestLine,
    SupplierOffer,
    SupplierOfferLine,
    SupplierRFQ,
    SupplierRFQLine,
)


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
            "id", "reference", "rfq", "supplier", "supplier_name_snapshot", "date", "valid_until",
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
    queryset = SupplierOffer.objects.select_related("supplier", "rfq").prefetch_related("lines")
    serializer_class = SupplierOfferSerializer
    allowed_roles = {"company_admin", "export_manager", "import_officer"}
    filterset_fields = ["supplier", "rfq", "selected", "currency"]

    @action(detail=False, methods=["get"], url_path="compare")
    def compare(self, request):
        qs = self.get_queryset()
        rfq_id = request.query_params.get("rfq")
        if rfq_id:
            qs = qs.filter(rfq_id=rfq_id)
        offers = sorted(qs, key=lambda o: o.total_amount)
        return Response([
            {
                "id": str(o.id),
                "reference": o.reference,
                "supplier": o.supplier_name_snapshot,
                "currency": o.currency,
                "total_amount": str(o.total_amount),
                "incoterm": o.incoterm,
                "lead_time_days": o.lead_time_days,
                "payment_terms": o.payment_terms,
                "selected": o.selected,
                "is_lowest": idx == 0,
            }
            for idx, o in enumerate(offers)
        ])

    @action(detail=True, methods=["post"], url_path="select")
    def select_offer(self, request, pk=None):
        offer = self.get_object()
        with transaction.atomic():
            if offer.rfq_id:
                SupplierOffer.objects.filter(company=request.company, rfq_id=offer.rfq_id).update(selected=False)
            offer.selected = True
            offer.save(update_fields=["selected"])
            log_action(request.company, request.user, "supplier_offer.selected", "supplier_offer", offer.id)
        return Response(SupplierOfferSerializer(offer).data)

    @action(detail=True, methods=["post"], url_path="convert-to-po")
    def convert_to_po(self, request, pk=None):
        offer = self.get_object()
        with transaction.atomic():
            po = PurchaseOrder.objects.create(
                company=request.company,
                created_by=request.user,
                number=next_number(request.company, "PO", timezone.now().year),
                supplier=offer.supplier,
                supplier_name_snapshot=offer.supplier.name,
                offer=offer,
                date=timezone.now().date(),
                currency=offer.currency,
                incoterm=offer.incoterm,
                payment_terms=offer.payment_terms,
                delivery_destination=request.data.get("delivery_destination", ""),
                notes=f"Converted from supplier offer {offer.reference}",
            )
            subtotal = Decimal("0.00")
            for line in offer.lines.select_related("product"):
                amt = round_money(line.quantity * line.unit_price)
                subtotal += amt
                PurchaseOrderLine.objects.create(
                    company=po.company,
                    created_by=request.user,
                    purchase_order=po,
                    product=line.product,
                    sku_snapshot=line.product.sku,
                    name_snapshot=line.product.name,
                    hs_code_snapshot=line.product.hs_code,
                    unit_snapshot=line.product.unit,
                    quantity=line.quantity,
                    unit_price=line.unit_price,
                    line_amount=amt,
                )
            po.subtotal = round_money(subtotal)
            po.grand_total = round_money(subtotal)
            po.save(update_fields=["subtotal", "grand_total"])
            offer.selected = True
            offer.save(update_fields=["selected"])
            log_action(request.company, request.user, "po.created_from_offer", "purchase_order", po.id, after={"offer_id": str(offer.id)})
        return Response(PurchaseOrderSerializer(po).data, status=status.HTTP_201_CREATED)


class PurchaseRequestLineSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = PurchaseRequestLine
        fields = ["id", "product", "sku_snapshot", "name_snapshot", "quantity", "estimated_unit_price", "notes"]
        read_only_fields = ["id", "sku_snapshot", "name_snapshot"]

    def validate_product(self, value):
        return self.validate_same_company(value, "product")


class PurchaseRequestSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    lines = PurchaseRequestLineSerializer(many=True)
    department_name = serializers.CharField(source="department.name", read_only=True, default=None)

    class Meta:
        model = PurchaseRequest
        fields = [
            "id", "number", "department", "department_name", "needed_by",
            "status", "justification", "rejection_reason", "approved_by", "approved_at",
            "lines", "version", "created_at",
        ]
        read_only_fields = ["id", "number", "status", "rejection_reason", "approved_by", "approved_at", "created_at"]

    def validate_department(self, value):
        return self.validate_same_company(value, "department")

    @transaction.atomic
    def create(self, validated_data):
        lines_data = validated_data.pop("lines", [])
        if not lines_data:
            raise serializers.ValidationError({"lines": ["Add at least one line."]})
        pr = PurchaseRequest.objects.create(**validated_data, number=next_number(validated_data["company"], "PR", timezone.now().year))
        for item in lines_data:
            p = item["product"]
            PurchaseRequestLine.objects.create(
                company=pr.company,
                created_by=self.context["request"].user,
                purchase_request=pr,
                product=p,
                sku_snapshot=p.sku,
                name_snapshot=p.name,
                quantity=item["quantity"],
                estimated_unit_price=item.get("estimated_unit_price", Decimal("0")),
                notes=item.get("notes", ""),
            )
        return pr


class PurchaseRequestViewSet(CompanyViewSet):
    queryset = PurchaseRequest.objects.select_related("department").prefetch_related("lines")
    serializer_class = PurchaseRequestSerializer
    allowed_roles = {"company_admin", "export_manager", "import_officer", "merchandiser"}
    filterset_fields = ["status", "department"]
    search_fields = ["number", "justification"]

    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        pr = self.get_object()
        if pr.status != DocumentStatus.DRAFT:
            raise BusinessRuleError("Only draft purchase requests can be submitted.")
        pr.status = DocumentStatus.SUBMITTED
        pr.save(update_fields=["status"])
        return Response(PurchaseRequestSerializer(pr).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        pr = self.get_object()
        if pr.status != DocumentStatus.SUBMITTED:
            raise BusinessRuleError("Only submitted purchase requests can be approved.")
        if not has_role(request.user, APPROVER_ROLES):
            return Response({"code": "permission_denied", "message": "Manager or admin approval required.", "fields": {}}, status=403)
        pr.status = DocumentStatus.APPROVED
        pr.approved_by = request.user
        pr.approved_at = timezone.now()
        pr.save(update_fields=["status", "approved_by", "approved_at"])
        log_action(request.company, request.user, "pr.approved", "purchase_request", pr.id)
        return Response(PurchaseRequestSerializer(pr).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        pr = self.get_object()
        reason = (request.data.get("reason") or "").strip()
        if not reason:
            raise BusinessRuleError("Rejection reason is required.")
        pr.status = DocumentStatus.CANCELLED
        pr.rejection_reason = reason
        pr.save(update_fields=["status", "rejection_reason"])
        return Response(PurchaseRequestSerializer(pr).data)


class SupplierRFQLineSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = SupplierRFQLine
        fields = ["id", "product", "sku_snapshot", "name_snapshot", "quantity", "specs"]
        read_only_fields = ["id", "sku_snapshot", "name_snapshot"]

    def validate_product(self, value):
        return self.validate_same_company(value, "product")


class SupplierRFQSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    lines = SupplierRFQLineSerializer(many=True)

    class Meta:
        model = SupplierRFQ
        fields = [
            "id", "number", "purchase_request", "suppliers", "issue_date",
            "closing_date", "currency", "incoterm", "status", "notes",
            "lines", "version", "created_at",
        ]
        read_only_fields = ["id", "number", "status", "created_at"]

    def validate_purchase_request(self, value):
        return self.validate_same_company(value, "purchase_request")

    def validate_suppliers(self, value):
        for s in value:
            self.validate_same_company(s, "suppliers")
        return value

    @transaction.atomic
    def create(self, validated_data):
        lines_data = validated_data.pop("lines", [])
        suppliers = validated_data.pop("suppliers", [])
        if not lines_data:
            raise serializers.ValidationError({"lines": ["Add at least one RFQ line."]})
        rfq = SupplierRFQ.objects.create(**validated_data, number=next_number(validated_data["company"], "RFQ", timezone.now().year))
        if suppliers:
            rfq.suppliers.set(suppliers)
        for item in lines_data:
            p = item["product"]
            SupplierRFQLine.objects.create(
                company=rfq.company,
                created_by=self.context["request"].user,
                rfq=rfq,
                product=p,
                sku_snapshot=p.sku,
                name_snapshot=p.name,
                quantity=item["quantity"],
                specs=item.get("specs", ""),
            )
        return rfq


class SupplierRFQViewSet(CompanyViewSet):
    queryset = SupplierRFQ.objects.select_related("purchase_request").prefetch_related("suppliers", "lines")
    serializer_class = SupplierRFQSerializer
    allowed_roles = {"company_admin", "export_manager", "import_officer"}
    filterset_fields = ["status", "purchase_request"]

    @action(detail=True, methods=["post"])
    def issue(self, request, pk=None):
        rfq = self.get_object()
        rfq.status = SupplierRFQ.Status.ISSUED
        rfq.save(update_fields=["status"])
        log_action(request.company, request.user, "rfq.issued", "supplier_rfq", rfq.id)
        return Response(SupplierRFQSerializer(rfq).data)

    @action(detail=True, methods=["post"])
    def close(self, request, pk=None):
        rfq = self.get_object()
        rfq.status = SupplierRFQ.Status.CLOSED
        rfq.save(update_fields=["status"])
        return Response(SupplierRFQSerializer(rfq).data)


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
            "id", "number", "revision", "parent", "status", "supplier", "supplier_name_snapshot",
            "offer", "delivery_destination", "date", "expected_date", "currency", "exchange_rate", "incoterm",
            "payment_terms", "subtotal", "freight", "insurance", "grand_total", "notes",
            "lines", "version", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "number", "revision", "parent", "status", "supplier_name_snapshot", "subtotal", "grand_total", "created_at", "updated_at"]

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

    @action(detail=True, methods=["post"], url_path="revise")
    def revise(self, request, pk=None):
        po = self.get_object()
        if po.status not in {DocumentStatus.APPROVED, DocumentStatus.ISSUED}:
            raise BusinessRuleError("Only approved or issued purchase orders can be revised.")
        with transaction.atomic():
            new_rev = PurchaseOrder.objects.create(
                company=po.company,
                created_by=request.user,
                number=po.number,
                revision=po.revision + 1,
                parent=po,
                status=DocumentStatus.DRAFT,
                supplier=po.supplier,
                supplier_name_snapshot=po.supplier_name_snapshot,
                offer=po.offer,
                delivery_destination=po.delivery_destination,
                date=po.date,
                expected_date=po.expected_date,
                currency=po.currency,
                exchange_rate=po.exchange_rate,
                incoterm=po.incoterm,
                payment_terms=po.payment_terms,
                subtotal=po.subtotal,
                freight=po.freight,
                insurance=po.insurance,
                grand_total=po.grand_total,
                notes=request.data.get("notes", po.notes),
            )
            for line in po.lines.all():
                PurchaseOrderLine.objects.create(
                    company=new_rev.company,
                    created_by=request.user,
                    purchase_order=new_rev,
                    product=line.product,
                    sku_snapshot=line.sku_snapshot,
                    name_snapshot=line.name_snapshot,
                    hs_code_snapshot=line.hs_code_snapshot,
                    unit_snapshot=line.unit_snapshot,
                    quantity=line.quantity,
                    unit_price=line.unit_price,
                    line_amount=line.line_amount,
                )
            po.status = DocumentStatus.REVISED
            po.save(update_fields=["status"])
            log_action(request.company, request.user, "po.revised", "purchase_order", new_rev.id, after={"number": new_rev.number, "revision": new_rev.revision})
        return Response(PurchaseOrderSerializer(new_rev).data, status=status.HTTP_201_CREATED)


class GoodsReceiptLineSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    product_sku = serializers.CharField(source="po_line.sku_snapshot", read_only=True)
    accepted_qty = serializers.DecimalField(max_digits=18, decimal_places=4, read_only=True)

    class Meta:
        model = GoodsReceiptLine
        fields = [
            "id", "po_line", "product_sku", "lot_number", "received_qty",
            "shortage_qty", "damage_qty", "accepted_qty", "inspection_result", "warehouse_location", "notes",
        ]
        read_only_fields = ["id", "product_sku", "accepted_qty"]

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
