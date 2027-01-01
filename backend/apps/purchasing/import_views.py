from decimal import Decimal
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.audit.services import log_action
from apps.core.exceptions import BusinessRuleError
from apps.core.models import round_money
from apps.core.permissions import APPROVER_ROLES, ensure_company_context, has_role
from apps.core.viewsets import CompanySerializerMixin, CompanyViewSet
from apps.documents.services import next_number
from .models import CustomsClearance, ImportRequest, ImportRequestLine, PurchaseOrder


class ImportRequestLineSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = ImportRequestLine
        fields = ["id", "product", "sku_snapshot", "name_snapshot", "quantity", "unit_price", "line_total"]
        read_only_fields = ["id", "sku_snapshot", "name_snapshot", "line_total"]

    def validate_product(self, value):
        return self.validate_same_company(value, "product")


class ImportRequestSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    lines = ImportRequestLineSerializer(many=True)
    supplier_name = serializers.CharField(source="supplier.name", read_only=True)
    requester_email = serializers.EmailField(source="requester.email", read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True, default=None)
    branch_name = serializers.CharField(source="branch.name", read_only=True, default=None)
    warehouse_name = serializers.CharField(source="destination_warehouse.name", read_only=True, default=None)
    po_number = serializers.CharField(source="purchase_order.number", read_only=True, default=None)
    shipment_number = serializers.CharField(source="shipment.number", read_only=True, default=None)

    class Meta:
        model = ImportRequest
        fields = [
            "id", "number", "requester", "requester_email",
            "department", "department_name", "branch", "branch_name",
            "supplier", "supplier_name", "destination_warehouse", "warehouse_name",
            "purchase_order", "po_number", "shipment", "shipment_number",
            "currency", "total_value", "estimated_cost", "actual_cost",
            "country_of_origin", "country_of_supply", "purpose",
            "required_delivery_date", "required_permits", "supporting_docs",
            "status", "approval_deadline", "approval_history",
            "lines", "version", "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "number", "requester", "requester_email",
            "total_value", "status", "approval_history", "created_at", "updated_at",
        ]

    def validate_supplier(self, value):
        return self.validate_same_company(value, "supplier")

    def validate_department(self, value):
        return self.validate_same_company(value, "department")

    def validate_branch(self, value):
        return self.validate_same_company(value, "branch")

    def validate_destination_warehouse(self, value):
        return self.validate_same_company(value, "destination_warehouse")

    def validate_purchase_order(self, value):
        return self.validate_same_company(value, "purchase_order")

    def validate_shipment(self, value):
        return self.validate_same_company(value, "shipment")

    @transaction.atomic
    def create(self, validated_data):
        lines_data = validated_data.pop("lines", [])
        if not lines_data:
            raise serializers.ValidationError({"lines": ["Add at least one import line."]})
        user = self.context["request"].user
        company = validated_data["company"]
        imp = ImportRequest.objects.create(
            **validated_data,
            requester=user,
            number=next_number(company, "IMP", timezone.now().year),
            approval_history=[{"action": "created", "actor": user.email, "comment": "", "at": timezone.now().isoformat()}],
        )
        total = Decimal("0.00")
        for item in lines_data:
            p = item["product"]
            line_total = round_money(item["quantity"] * item["unit_price"])
            total += line_total
            ImportRequestLine.objects.create(
                company=company,
                created_by=user,
                import_request=imp,
                product=p,
                sku_snapshot=p.sku,
                name_snapshot=p.name,
                quantity=item["quantity"],
                unit_price=item["unit_price"],
                line_total=line_total,
            )
        imp.total_value = round_money(total)
        imp.save(update_fields=["total_value"])
        return imp


class CustomsClearanceSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    import_number = serializers.CharField(source="import_request.number", read_only=True, default=None)
    shipment_number = serializers.CharField(source="shipment.number", read_only=True, default=None)
    agent_name = serializers.CharField(source="clearance_agent.name", read_only=True, default=None)

    class Meta:
        model = CustomsClearance
        fields = [
            "id", "import_request", "import_number", "shipment", "shipment_number",
            "declaration_reference", "declaration_date", "customs_office",
            "declared_value", "currency", "assessment_amount", "duties_and_taxes",
            "inspection_status", "payment_reference", "clearance_agent", "agent_name",
            "release_date", "notes", "version", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_import_request(self, value):
        return self.validate_same_company(value, "import_request")

    def validate_shipment(self, value):
        return self.validate_same_company(value, "shipment")

    def validate_clearance_agent(self, value):
        return self.validate_same_company(value, "clearance_agent")


def _append_history(imp: ImportRequest, action_name: str, user, comment: str = ""):
    hist = list(imp.approval_history or [])
    hist.append({
        "action": action_name,
        "actor": user.email,
        "comment": comment,
        "at": timezone.now().isoformat(),
    })
    imp.approval_history = hist


class ImportRequestViewSet(CompanyViewSet):
    queryset = ImportRequest.objects.select_related(
        "requester", "department", "branch", "supplier",
        "destination_warehouse", "purchase_order", "shipment",
    ).prefetch_related("lines")
    serializer_class = ImportRequestSerializer
    required_feature = "import"
    allowed_roles = {"company_admin", "export_manager", "import_officer", "documentation_officer"}
    filterset_fields = ["status", "supplier", "department", "branch", "currency"]
    search_fields = ["number", "purpose", "supplier__name"]

    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        imp = self.get_object()
        if imp.status not in {ImportRequest.Status.DRAFT, ImportRequest.Status.RETURNED}:
            raise BusinessRuleError("Only draft or returned import requests can be submitted.")
        imp.status = ImportRequest.Status.SUBMITTED
        _append_history(imp, "submitted", request.user, request.data.get("comment", ""))
        imp.save(update_fields=["status", "approval_history", "updated_at"])
        log_action(request.company, request.user, "import.submitted", "import_request", imp.id)
        return Response(ImportRequestSerializer(imp).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        imp = self.get_object()
        if imp.status != ImportRequest.Status.SUBMITTED:
            raise BusinessRuleError("Only pending import requests can be approved.")
        if not has_role(request.user, APPROVER_ROLES):
            return Response({"code": "permission_denied", "message": "Manager or admin required to approve import request.", "fields": {}}, status=403)
        imp.status = ImportRequest.Status.APPROVED
        _append_history(imp, "approved", request.user, request.data.get("comment", ""))
        imp.save(update_fields=["status", "approval_history", "updated_at"])
        log_action(request.company, request.user, "import.approved", "import_request", imp.id)
        return Response(ImportRequestSerializer(imp).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        imp = self.get_object()
        reason = (request.data.get("comment") or request.data.get("reason") or "").strip()
        if not reason:
            raise BusinessRuleError("A rejection reason is required.")
        if not has_role(request.user, APPROVER_ROLES):
            return Response({"code": "permission_denied", "message": "Manager or admin required.", "fields": {}}, status=403)
        imp.status = ImportRequest.Status.REJECTED
        _append_history(imp, "rejected", request.user, reason)
        imp.save(update_fields=["status", "approval_history", "updated_at"])
        log_action(request.company, request.user, "import.rejected", "import_request", imp.id, after={"reason": reason})
        return Response(ImportRequestSerializer(imp).data)

    @action(detail=True, methods=["post"], url_path="return-for-correction")
    def return_for_correction(self, request, pk=None):
        imp = self.get_object()
        comment = (request.data.get("comment") or request.data.get("reason") or "").strip()
        if not comment:
            raise BusinessRuleError("Add a comment explaining what needs correction.")
        imp.status = ImportRequest.Status.RETURNED
        _append_history(imp, "returned", request.user, comment)
        imp.save(update_fields=["status", "approval_history", "updated_at"])
        return Response(ImportRequestSerializer(imp).data)

    @action(detail=True, methods=["post"], url_path="update-status")
    def update_status(self, request, pk=None):
        imp = self.get_object()
        new_status = request.data.get("status", "")
        valid = {c[0] for c in ImportRequest.Status.choices}
        if new_status not in valid:
            raise BusinessRuleError(f"Invalid status '{new_status}'.")
        imp.status = new_status
        _append_history(imp, f"status:{new_status}", request.user, request.data.get("comment", ""))
        imp.save(update_fields=["status", "approval_history", "updated_at"])
        log_action(request.company, request.user, "import.status_updated", "import_request", imp.id, after={"status": new_status})
        return Response(ImportRequestSerializer(imp).data)

    @action(detail=True, methods=["post"], url_path="link-po")
    def link_po(self, request, pk=None):
        imp = self.get_object()
        po_id = request.data.get("purchase_order")
        po = PurchaseOrder.objects.filter(pk=po_id, company=request.company).first()
        if not po:
            raise BusinessRuleError("Purchase order not found in your company.")
        imp.purchase_order = po
        imp.status = ImportRequest.Status.PO_ISSUED
        _append_history(imp, "po_linked", request.user, f"Linked PO {po.number}")
        imp.save(update_fields=["purchase_order", "status", "approval_history", "updated_at"])
        return Response(ImportRequestSerializer(imp).data)


class CustomsClearanceViewSet(CompanyViewSet):
    queryset = CustomsClearance.objects.select_related("import_request", "shipment", "clearance_agent")
    serializer_class = CustomsClearanceSerializer
    allowed_roles = {"company_admin", "export_manager", "import_officer", "documentation_officer"}
    filterset_fields = ["inspection_status", "import_request", "shipment"]
    search_fields = ["declaration_reference", "customs_office", "payment_reference"]

    @action(detail=True, methods=["post"])
    def release(self, request, pk=None):
        cc = self.get_object()
        cc.inspection_status = CustomsClearance.InspectionStatus.RELEASED
        cc.release_date = request.data.get("release_date") or timezone.now().date()
        cc.save(update_fields=["inspection_status", "release_date", "updated_at"])
        if cc.import_request_id:
            imp = cc.import_request
            imp.status = ImportRequest.Status.CUSTOMS_RELEASED
            _append_history(imp, "customs_released", request.user, f"Ref {cc.declaration_reference}")
            imp.save(update_fields=["status", "approval_history", "updated_at"])
        log_action(request.company, request.user, "customs.released", "customs_clearance", cc.id)
        return Response(CustomsClearanceSerializer(cc).data)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def import_dashboard_view(request):
    company, _ = ensure_company_context(request)
    if not company:
        return Response({"code": "company_inactive", "message": "No active company workspace.", "fields": {}}, status=403)
    qs = ImportRequest.objects.filter(company=company)
    agg = qs.aggregate(
        total_value=Sum("total_value"),
        estimated_cost=Sum("estimated_cost"),
        actual_cost=Sum("actual_cost"),
    )
    return Response({
        "total_requests": qs.count(),
        "pending_approvals": qs.filter(status=ImportRequest.Status.SUBMITTED).count(),
        "approved_imports": qs.filter(status=ImportRequest.Status.APPROVED).count(),
        "active_orders": qs.filter(status__in=[ImportRequest.Status.PO_ISSUED, ImportRequest.Status.CARGO_READY, ImportRequest.Status.BOOKED]).count(),
        "in_transit": qs.filter(status=ImportRequest.Status.IN_TRANSIT).count(),
        "arrived": qs.filter(status=ImportRequest.Status.ARRIVED).count(),
        "customs_pending": qs.filter(status=ImportRequest.Status.CUSTOMS_PROCESSING).count(),
        "customs_released": qs.filter(status=ImportRequest.Status.CUSTOMS_RELEASED).count(),
        "completed": qs.filter(status=ImportRequest.Status.COMPLETED).count(),
        "total_import_value": str(agg["total_value"] or Decimal("0.00")),
        "estimated_import_costs": str(agg["estimated_cost"] or Decimal("0.00")),
        "actual_import_costs": str(agg["actual_cost"] or Decimal("0.00")),
    })
