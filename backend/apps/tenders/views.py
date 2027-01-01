from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.audit.services import log_action
from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import APPROVER_ROLES, has_role
from apps.core.viewsets import CompanySerializerMixin, CompanyViewSet
from apps.documents.services import next_number
from apps.sales.models import SalesOrder
from .models import Tender, TenderTask


class TenderTaskSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    owner_email = serializers.EmailField(source="owner.email", read_only=True, default=None)

    class Meta:
        model = TenderTask
        fields = ["id", "title", "owner", "owner_email", "due_date", "is_done"]
        read_only_fields = ["id", "owner_email"]


class TenderSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    tasks = TenderTaskSerializer(many=True, read_only=True)

    class Meta:
        model = Tender
        fields = [
            "id", "reference", "title", "issuer", "buyer", "closing_at", "timezone_name",
            "status", "go_no_go", "go_no_go_reason", "estimated_value", "currency",
            "bid_security_amount", "bid_security_bank", "bid_security_expiry",
            "bid_security_returned_date", "notes", "tasks", "version", "created_at",
        ]
        read_only_fields = ["id", "tasks", "created_at"]

    def validate_buyer(self, value):
        return self.validate_same_company(value, "buyer")


class TenderViewSet(CompanyViewSet):
    queryset = Tender.objects.prefetch_related("tasks__owner")
    serializer_class = TenderSerializer
    allowed_roles = {"company_admin", "export_manager", "tender_officer"}
    filterset_fields = ["status", "go_no_go"]
    search_fields = ["reference", "title", "issuer"]

    @action(detail=True, methods=["get", "post"], url_path="tasks")
    def tasks(self, request, pk=None):
        tender = self.get_object()
        if request.method == "GET":
            return Response(TenderTaskSerializer(tender.tasks.all(), many=True).data)
        s = TenderTaskSerializer(data=request.data, context={"request": request})
        s.is_valid(raise_exception=True)
        task = s.save(company=request.company, created_by=request.user, tender=tender)
        return Response(TenderTaskSerializer(task).data, status=201)

    @action(detail=True, methods=["post"], url_path="decision")
    def decision(self, request, pk=None):
        if not has_role(request.user, APPROVER_ROLES):
            return Response({"code": "permission_denied", "message": "Manager or admin required for go/no-go decision.", "fields": {}}, status=403)
        tender = self.get_object()
        dec = request.data.get("go_no_go")
        reason = (request.data.get("reason") or "").strip()
        if dec not in {"go", "no_go"} or not reason:
            raise BusinessRuleError("Choose 'go' or 'no_go' and provide a reason.")
        tender.go_no_go = dec
        tender.go_no_go_reason = reason
        tender.status = Tender.Status.PREPARING if dec == "go" else Tender.Status.CANCELLED
        tender.save(update_fields=["go_no_go", "go_no_go_reason", "status"])
        log_action(request.company, request.user, "tender.decision", "tender", tender.id, after={"decision": dec, "reason": reason})
        return Response(TenderSerializer(tender).data)

    @action(detail=True, methods=["post"], url_path="convert")
    def convert_to_order(self, request, pk=None):
        tender = self.get_object()
        if tender.status != Tender.Status.WON:
            raise BusinessRuleError("Only a won tender can be converted to a sales order.")
        if not tender.buyer:
            raise BusinessRuleError("Assign a buyer partner to the tender before converting.")
        so = SalesOrder.objects.create(
            company=request.company,
            created_by=request.user,
            number=next_number(request.company, "SO", timezone.now().year),
            tender=tender,
            buyer=tender.buyer,
            buyer_name_snapshot=tender.buyer.name,
            date=timezone.now().date(),
            currency=tender.currency,
            grand_total=tender.estimated_value,
            subtotal=tender.estimated_value,
            notes=f"Converted from won tender {tender.reference}: {tender.title}",
        )
        log_action(request.company, request.user, "tender.converted", "tender", tender.id, after={"sales_order_id": str(so.id)})
        return Response({"sales_order_id": str(so.id), "number": so.number}, status=status.HTTP_201_CREATED)
