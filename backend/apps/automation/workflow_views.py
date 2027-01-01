from decimal import Decimal
from django.db.models import Sum
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.core.models import DocumentStatus, round_money
from apps.core.permissions import ensure_company_context
from apps.core.viewsets import CompanySerializerMixin, CompanyViewSet
from apps.finance.models import Payment, PaymentAllocation
from apps.purchasing.models import ImportRequest, PurchaseOrder
from apps.sales.models import BuyerInquiry, Quotation, SalesOrder
from apps.shipping.models import CargoPackage, CommercialInvoice, Shipment, ShipmentCharge, ShipmentLeg
from .models import IntegrationConfig, WorkflowDefinition


class WorkflowDefinitionSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    branch_name = serializers.CharField(source="branch.name", read_only=True, default=None)
    department_name = serializers.CharField(source="department.name", read_only=True, default=None)

    class Meta:
        model = WorkflowDefinition
        fields = [
            "id", "name", "module", "trigger_event", "stages",
            "amount_threshold", "branch", "branch_name",
            "department", "department_name", "required_documents",
            "is_active", "version", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_branch(self, value):
        return self.validate_same_company(value, "branch")

    def validate_department(self, value):
        return self.validate_same_company(value, "department")


class IntegrationConfigSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = IntegrationConfig
        fields = [
            "id", "category", "provider_name", "endpoint_url",
            "is_enabled", "status", "last_checked_at", "last_error",
            "notes", "version", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "last_checked_at", "last_error", "created_at", "updated_at"]


class WorkflowDefinitionViewSet(CompanyViewSet):
    queryset = WorkflowDefinition.objects.select_related("branch", "department")
    serializer_class = WorkflowDefinitionSerializer
    allowed_roles = {"company_admin"}
    filterset_fields = ["module", "is_active", "branch", "department"]
    search_fields = ["name", "trigger_event"]


class IntegrationConfigViewSet(CompanyViewSet):
    queryset = IntegrationConfig.objects.all()
    serializer_class = IntegrationConfigSerializer
    required_feature = "integrations"
    allowed_roles = {"company_admin"}
    filterset_fields = ["category", "status", "is_enabled"]
    search_fields = ["provider_name"]


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def role_dashboard_view(request, role_key: str):
    """Returns real DB aggregations tailored to each operational/management role."""
    company, _ = ensure_company_context(request)
    if not company:
        return Response({"code": "company_inactive", "message": "No active company.", "fields": {}}, status=403)

    if role_key == "company_admin":
        return Response({
            "role": "company_admin",
            "total_imports": ImportRequest.objects.filter(company=company).count(),
            "total_exports": SalesOrder.objects.filter(company=company).count(),
            "active_purchase_orders": PurchaseOrder.objects.filter(company=company, status__in=[DocumentStatus.APPROVED, DocumentStatus.ISSUED]).count(),
            "active_sales_orders": SalesOrder.objects.filter(company=company, status__in=[DocumentStatus.APPROVED, DocumentStatus.ISSUED]).count(),
            "active_shipments": Shipment.objects.filter(company=company).exclude(status__in=[Shipment.Status.DELIVERED, Shipment.Status.CLOSED]).count(),
            "pending_approvals": (
                ImportRequest.objects.filter(company=company, status=ImportRequest.Status.SUBMITTED).count()
                + Quotation.objects.filter(company=company, status=DocumentStatus.SUBMITTED).count()
                + PurchaseOrder.objects.filter(company=company, status=DocumentStatus.SUBMITTED).count()
            ),
            "configured_integrations": IntegrationConfig.objects.filter(company=company, status=IntegrationConfig.Status.CONFIGURED).count(),
        })

    if role_key == "import_manager":
        qs = ImportRequest.objects.filter(company=company)
        return Response({
            "role": "import_manager",
            "pending_import_requests": qs.filter(status=ImportRequest.Status.SUBMITTED).count(),
            "approved_imports": qs.filter(status=ImportRequest.Status.APPROVED).count(),
            "cargo_in_transit": qs.filter(status=ImportRequest.Status.IN_TRANSIT).count(),
            "arrived_shipments": qs.filter(status=ImportRequest.Status.ARRIVED).count(),
            "customs_processing": qs.filter(status=ImportRequest.Status.CUSTOMS_PROCESSING).count(),
            "total_import_expenditure": str(round_money(qs.aggregate(t=Sum("actual_cost"))["t"] or Decimal("0.00"))),
        })

    if role_key == "export_manager":
        expected = CommercialInvoice.objects.filter(
            company=company, status__in=[DocumentStatus.ISSUED, DocumentStatus.CLOSED]
        ).aggregate(t=Sum("grand_total"))["t"] or Decimal("0.00")
        received = PaymentAllocation.objects.filter(
            company=company, payment__direction=Payment.Direction.INBOUND, payment__status=Payment.Status.APPROVED
        ).aggregate(t=Sum("amount"))["t"] or Decimal("0.00")
        return Response({
            "role": "export_manager",
            "buyer_inquiries": BuyerInquiry.objects.filter(company=company).count(),
            "export_quotations": Quotation.objects.filter(company=company).count(),
            "confirmed_orders": SalesOrder.objects.filter(company=company, status__in=[DocumentStatus.APPROVED, DocumentStatus.ISSUED]).count(),
            "active_export_shipments": Shipment.objects.filter(company=company, direction="export").exclude(status__in=[Shipment.Status.DELIVERED, Shipment.Status.CLOSED]).count(),
            "export_proceeds": str(round_money(received)),
            "outstanding_buyer_payments": str(max(Decimal("0.00"), round_money(expected - received))),
        })

    if role_key == "logistics_manager":
        shp = Shipment.objects.filter(company=company)
        pkg_agg = CargoPackage.objects.filter(company=company).aggregate(cbm=Sum("calculated_cbm"), kg=Sum("total_gross_kg"))
        return Response({
            "role": "logistics_manager",
            "active_shipments": shp.exclude(status__in=[Shipment.Status.DELIVERED, Shipment.Status.CLOSED]).count(),
            "railway_legs": ShipmentLeg.objects.filter(company=company, mode="rail").count(),
            "total_cargo_cbm": str(pkg_agg["cbm"] or Decimal("0")),
            "total_cargo_kg": str(pkg_agg["kg"] or Decimal("0")),
            "freight_expenditure": str(round_money(ShipmentCharge.objects.filter(company=company).aggregate(t=Sum("actual_amount"))["t"] or Decimal("0.00"))),
        })

    if role_key == "finance_manager":
        inbound = Payment.objects.filter(company=company, direction=Payment.Direction.INBOUND, status=Payment.Status.APPROVED).aggregate(t=Sum("amount"))["t"] or Decimal("0.00")
        outbound = Payment.objects.filter(company=company, direction=Payment.Direction.OUTBOUND, status=Payment.Status.APPROVED).aggregate(t=Sum("amount"))["t"] or Decimal("0.00")
        return Response({
            "role": "finance_manager",
            "approved_receipts": str(round_money(inbound)),
            "approved_supplier_payments": str(round_money(outbound)),
            "pending_payment_approvals": Payment.objects.filter(company=company, status=Payment.Status.DRAFT).count(),
            "freight_charges_unpaid": ShipmentCharge.objects.filter(company=company, payment_status="unpaid").count(),
        })

    return Response({"code": "not_found", "message": f"Unknown dashboard role '{role_key}'.", "fields": {}}, status=404)
