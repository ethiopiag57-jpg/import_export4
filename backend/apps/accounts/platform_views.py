import csv
import io
import secrets
from django.db import connection, transaction
from django.db.models import Sum
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from apps.audit.models import AuditLog, OutboxEvent
from apps.audit.services import log_action
from apps.audit.views import AuditLogSerializer
from apps.core.exceptions import ConflictError
from apps.core.permissions import IsCompanyAdmin, IsPlatformAdmin, IsPlatformSuperAdmin, RolePermission, ensure_company_context
from apps.documents.models import Attachment
from apps.inventory.models import Warehouse
from .models import (
    Company,
    CompanyBranch,
    CompanyDocument,
    CompanyRegistration,
    CompanySetting,
    CompanySubscription,
    Department,
    Membership,
    SubscriptionPlan,
)
from .serializers import (
    CompanyBranchSerializer,
    CompanyDocumentSerializer,
    CompanyRegistrationDecisionSerializer,
    CompanyRegistrationSerializer,
    CompanySerializer,
    CompanySettingSerializer,
    CompanySubscriptionSerializer,
    DepartmentSerializer,
    SubscriptionPlanSerializer,
)
from .services import (
    activate_company,
    approve_company_registration,
    check_branch_limit,
    get_active_subscription,
    reject_company_registration,
    request_info_company_registration,
    suspend_company,
)


# ---------------------------------------------------------------------------
# Public Company Registration Application
# ---------------------------------------------------------------------------

@api_view(["GET"])
@permission_classes([AllowAny])
def public_plans_view(request):
    plans = SubscriptionPlan.objects.filter(is_active=True).order_by("monthly_price")
    return Response([
        {
            "id": str(p.id),
            "code": p.code,
            "name": p.name,
            "description": p.description,
            "monthly_price": str(p.monthly_price),
            "annual_price": str(p.annual_price),
            "billing_currency": p.billing_currency,
            "trial_days": p.trial_days,
            "max_employees": p.max_employees,
            "max_branches": p.max_branches,
        }
        for p in plans
    ])


@api_view(["POST"])
@permission_classes([AllowAny])
def company_registration_apply_view(request):
    serializer = CompanyRegistrationSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    reg = serializer.save(
        status=CompanyRegistration.Status.PENDING,
        history=[{"action": "submitted", "actor": serializer.validated_data["admin_email"], "note": "Application submitted", "at": timezone.now().isoformat()}],
    )
    return Response(CompanyRegistrationSerializer(reg).data, status=status.HTTP_201_CREATED)


# ---------------------------------------------------------------------------
# Platform Super Admin / Support Admin APIs
# ---------------------------------------------------------------------------

@api_view(["GET"])
@permission_classes([IsPlatformAdmin])
def platform_dashboard_view(request):
    companies = Company.objects.all()
    registrations = CompanyRegistration.objects.all()
    total_storage_bytes = Attachment.objects.aggregate(total=Sum("size_bytes"))["total"] or 0
    failed_jobs = OutboxEvent.objects.filter(status=OutboxEvent.Status.FAILED).count()
    pending_jobs = OutboxEvent.objects.filter(status=OutboxEvent.Status.PENDING).count()

    from decimal import Decimal
    from .models import PlatformModule, SupportTicket, User
    plan_breakdown = []
    monthly_revenue = Decimal("0.00")
    for plan in SubscriptionPlan.objects.all():
        active_cnt = plan.subscriptions.filter(status__in=["trial", "active"]).count()
        if plan.monthly_price:
            monthly_revenue += Decimal(str(plan.monthly_price)) * active_cnt
        plan_breakdown.append({
            "id": str(plan.id),
            "code": plan.code,
            "name": plan.name,
            "active_subscriptions": active_cnt,
        })

    recent_activities = AuditLogSerializer(
        AuditLog.objects.select_related("actor", "company").order_by("-at")[:10],
        many=True,
    ).data
    return Response({
        "total_companies": companies.count(),
        "active_companies": companies.filter(status=Company.Status.ACTIVE).count(),
        "suspended_companies": companies.filter(status=Company.Status.SUSPENDED).count(),
        "pending_registrations": registrations.filter(status=CompanyRegistration.Status.PENDING).count(),
        "info_requested_registrations": registrations.filter(status=CompanyRegistration.Status.INFO_REQUESTED).count(),
        "rejected_registrations": registrations.filter(status=CompanyRegistration.Status.REJECTED).count(),
        "total_users": User.objects.count(),
        "total_employees": Membership.objects.filter(is_active=True).count(),
        "total_branches": CompanyBranch.objects.count(),
        "active_subscriptions": CompanySubscription.objects.filter(status__in=["trial", "active"]).count(),
        "monthly_revenue": f"{monthly_revenue:.2f}",
        "open_support_tickets": SupportTicket.objects.exclude(status__in=["resolved", "closed"]).count(),
        "active_modules": PlatformModule.objects.filter(is_enabled=True).count(),
        "total_storage_bytes": total_storage_bytes,
        "failed_background_jobs": failed_jobs,
        "pending_background_jobs": pending_jobs,
        "subscription_breakdown": plan_breakdown,
        "recent_activities": recent_activities,
        "system_health": "healthy" if failed_jobs == 0 else "degraded",
    })


@api_view(["GET"])
@permission_classes([IsPlatformAdmin])
def platform_system_health_view(request):
    db_ok = True
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        db_ok = False

    failed_events = OutboxEvent.objects.filter(status=OutboxEvent.Status.FAILED).order_by("-created_at")[:20]
    return Response({
        "database": "ok" if db_ok else "unreachable",
        "outbox_pending": OutboxEvent.objects.filter(status=OutboxEvent.Status.PENDING).count(),
        "outbox_failed": OutboxEvent.objects.filter(status=OutboxEvent.Status.FAILED).count(),
        "outbox_processed": OutboxEvent.objects.filter(status=OutboxEvent.Status.PROCESSED).count(),
        "failed_jobs": [
            {
                "id": str(e.id),
                "company_id": str(e.company_id),
                "event_type": e.event_type,
                "attempts": e.attempts,
                "last_error": e.last_error,
                "created_at": e.created_at.isoformat(),
            }
            for e in failed_events
        ],
    })


class PlatformCompanyViewSet(viewsets.ModelViewSet):
    serializer_class = CompanySerializer
    permission_classes = [IsPlatformAdmin]
    filterset_fields = ["status", "country"]
    search_fields = ["name", "tin", "registration_no", "email"]

    def get_queryset(self):
        return Company.objects.select_related("subscription", "subscription__plan").all().order_by("-created_at")

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        if not request.user.is_superuser:
            return Response({"code": "permission_denied", "message": "Only Super Admin can create companies directly.", "fields": {}}, status=403)
        from .models import RoleChoices, User
        ser = CompanySerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        company = ser.save(status=Company.Status.ACTIVE)
        CompanySetting.objects.create(company=company, updated_by=request.user)

        plan_id = request.data.get("plan_id")
        if plan_id:
            plan = SubscriptionPlan.objects.filter(pk=plan_id).first()
            if plan:
                CompanySubscription.objects.create(company=company, plan=plan, status=CompanySubscription.Status.ACTIVE, starts_at=timezone.now().date())

        admin_email = (request.data.get("admin_email") or "").lower().strip()
        admin_name = (request.data.get("admin_name") or "Company Admin").strip()
        admin_password = request.data.get("admin_password") or secrets.token_urlsafe(12)
        if admin_email:
            user = User.objects.filter(email=admin_email).first()
            if not user:
                user = User.objects.create_user(email=admin_email, password=admin_password, name=admin_name)
            if not hasattr(user, "membership"):
                Membership.objects.create(user=user, company=company, role=RoleChoices.COMPANY_ADMIN, is_active=True)

        log_action(company, request.user, "platform.company_created", "company", company.id, after={"name": company.name})
        return Response(CompanySerializer(company).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"])
    def usage(self, request, pk=None):
        company = self.get_object()
        from apps.purchasing.models import ImportRequest, PurchaseOrder
        from apps.sales.models import SalesOrder
        from apps.shipping.models import Shipment
        storage_bytes = Attachment.objects.filter(company=company).aggregate(t=Sum("size_bytes"))["t"] or 0
        sub = get_active_subscription(company)
        branches = list(CompanyBranch.objects.filter(company=company).values("id", "name", "code", "status", "email", "phone")[:50])
        departments = list(Department.objects.filter(company=company).values("id", "name", "code", "status")[:50])
        users = list(
            company.memberships.select_related("user").values(
                "id", "role", "is_active", "user__name", "user__email", "user__is_active"
            )[:50]
        )
        documents = list(CompanyDocument.objects.filter(company=company).values("id", "title", "doc_type", "reference_no", "verified", "created_at")[:50])
        return Response({
            "company": CompanySerializer(company).data,
            "employees": company.memberships.filter(is_active=True).count(),
            "branches": CompanyBranch.objects.filter(company=company).count(),
            "departments": Department.objects.filter(company=company).count(),
            "warehouses": Warehouse.objects.filter(company=company).count(),
            "import_requests": ImportRequest.objects.filter(company=company).count(),
            "purchase_orders": PurchaseOrder.objects.filter(company=company).count(),
            "sales_orders": SalesOrder.objects.filter(company=company).count(),
            "shipments": Shipment.objects.filter(company=company).count(),
            "storage_bytes": storage_bytes,
            "subscription": CompanySubscriptionSerializer(sub).data if sub else None,
            "branch_list": branches,
            "department_list": departments,
            "user_list": users,
            "document_list": documents,
        })

    @action(detail=True, methods=["post"], permission_classes=[IsPlatformSuperAdmin])
    def suspend(self, request, pk=None):
        company = self.get_object()
        reason = (request.data.get("reason") or "").strip()
        updated = suspend_company(company, request.user, reason=reason)
        log_action(updated, request.user, "platform.company_suspended", "company", updated.id, after={"status": updated.status, "reason": reason})
        return Response(CompanySerializer(updated).data)

    @action(detail=True, methods=["post"], permission_classes=[IsPlatformSuperAdmin])
    def activate(self, request, pk=None):
        company = self.get_object()
        updated = activate_company(company, request.user)
        log_action(updated, request.user, "platform.company_activated", "company", updated.id, after={"status": updated.status})
        return Response(CompanySerializer(updated).data)


class PlatformRegistrationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = CompanyRegistrationSerializer
    permission_classes = [IsPlatformAdmin]
    filterset_fields = ["status", "country"]
    search_fields = ["company_name", "admin_email", "tin", "registration_no"]

    def get_queryset(self):
        return CompanyRegistration.objects.select_related("requested_plan", "reviewed_by", "approved_company").all()

    @action(detail=True, methods=["post"], permission_classes=[IsPlatformSuperAdmin])
    def approve(self, request, pk=None):
        reg = self.get_object()
        ser = CompanyRegistrationDecisionSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        plan = None
        if ser.validated_data.get("plan_id"):
            plan = SubscriptionPlan.objects.filter(pk=ser.validated_data["plan_id"]).first()
        company, admin_user, temp_password = approve_company_registration(
            reg,
            request.user,
            plan=plan,
            admin_password=ser.validated_data.get("admin_password", ""),
        )
        log_action(company, request.user, "platform.registration_approved", "company_registration", reg.id, after={"company_id": str(company.id)})
        data = CompanyRegistrationSerializer(reg).data
        data["company"] = CompanySerializer(company).data
        data["admin_email"] = admin_user.email
        if temp_password:
            data["temporary_admin_password"] = temp_password
        return Response(data)

    @action(detail=True, methods=["post"], permission_classes=[IsPlatformSuperAdmin])
    def reject(self, request, pk=None):
        reg = self.get_object()
        ser = CompanyRegistrationDecisionSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        updated = reject_company_registration(reg, request.user, ser.validated_data.get("reason", ""))
        return Response(CompanyRegistrationSerializer(updated).data)

    @action(detail=True, methods=["post"], url_path="request-info", permission_classes=[IsPlatformSuperAdmin])
    def request_info(self, request, pk=None):
        reg = self.get_object()
        ser = CompanyRegistrationDecisionSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        updated = request_info_company_registration(reg, request.user, ser.validated_data.get("reason", ""))
        return Response(CompanyRegistrationSerializer(updated).data)


class SubscriptionPlanViewSet(viewsets.ModelViewSet):
    serializer_class = SubscriptionPlanSerializer
    permission_classes = [IsPlatformAdmin]
    filterset_fields = ["is_active"]
    search_fields = ["code", "name"]

    def get_queryset(self):
        return SubscriptionPlan.objects.all()


class CompanySubscriptionViewSet(viewsets.ModelViewSet):
    serializer_class = CompanySubscriptionSerializer
    permission_classes = [IsPlatformAdmin]
    filterset_fields = ["status", "plan"]

    def get_queryset(self):
        return CompanySubscription.objects.select_related("company", "plan").all()


class PlatformAuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AuditLogSerializer
    permission_classes = [IsPlatformAdmin]
    filterset_fields = ["company", "action", "object_type"]
    search_fields = ["action", "object_type", "object_id"]

    def get_queryset(self):
        return AuditLog.objects.select_related("actor", "company").all()

    @action(detail=False, methods=["get"], url_path="export-csv")
    def export_csv(self, request):
        qs = self.filter_queryset(self.get_queryset())[:1000]
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["When", "Company", "Actor", "Action", "Object Type", "Object ID", "Request ID"])
        for a in qs:
            writer.writerow([a.at.isoformat(), a.company.name if a.company_id else "", a.actor.email if a.actor_id else "system", a.action, a.object_type, a.object_id, a.request_id])
        resp = HttpResponse(buf.getvalue(), content_type="text/csv; charset=utf-8")
        resp["Content-Disposition"] = 'attachment; filename="platform-audit-logs.csv"'
        return resp


@api_view(["POST"])
@permission_classes([IsPlatformSuperAdmin])
def platform_retry_failed_jobs_view(request):
    updated = OutboxEvent.objects.filter(status=OutboxEvent.Status.FAILED).update(status=OutboxEvent.Status.PENDING, last_error="")
    return Response({"retried": updated})


# ---------------------------------------------------------------------------
# Company Workspace APIs (Tenant-scoped)
# ---------------------------------------------------------------------------

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def company_dashboard_view(request):
    company, _ = ensure_company_context(request)
    if not company:
        return Response({"code": "company_inactive", "message": "No active company workspace.", "fields": {}}, status=403)
    from django.db.models import Count
    from apps.catalog.models import Product
    from apps.partners.models import Partner
    from apps.purchasing.models import ImportRequest, PurchaseOrder
    from apps.sales.models import SalesOrder
    from apps.shipping.models import Shipment
    from .models import Invitation, Role

    sub = get_active_subscription(company)
    employees_count = company.memberships.filter(is_active=True).count()
    branches_count = CompanyBranch.objects.filter(company=company).count()
    departments_count = Department.objects.filter(company=company).count()
    warehouses_count = Warehouse.objects.filter(company=company).count()
    documents_count = CompanyDocument.objects.filter(company=company).count()
    roles_count = Role.objects.filter(company=company, is_active=True).count()
    pending_invitations_count = Invitation.objects.filter(
        company=company, accepted_at__isnull=True, expires_at__gt=timezone.now()
    ).count()

    partners_count = Partner.objects.filter(company=company).count()
    products_count = Product.objects.filter(company=company).count()
    import_requests_count = ImportRequest.objects.filter(company=company).count()
    purchase_orders_count = PurchaseOrder.objects.filter(company=company).count()
    sales_orders_count = SalesOrder.objects.filter(company=company).count()
    shipments_count = Shipment.objects.filter(company=company).count()

    role_distribution = [
        {"role": row["role"], "count": row["count"]}
        for row in company.memberships.filter(is_active=True).values("role").annotate(count=Count("id")).order_by("-count")
    ]
    operations_chart = [
        {"label": "Partners", "value": partners_count, "color": "#4f46e5"},
        {"label": "Products", "value": products_count, "color": "#0284c7"},
        {"label": "Imports", "value": import_requests_count, "color": "#7c3aed"},
        {"label": "POs", "value": purchase_orders_count, "color": "#2563eb"},
        {"label": "Sales Orders", "value": sales_orders_count, "color": "#059669"},
        {"label": "Shipments", "value": shipments_count, "color": "#d97706"},
        {"label": "Warehouses", "value": warehouses_count, "color": "#0d9488"},
        {"label": "Docs", "value": documents_count, "color": "#64748b"},
    ]
    recent_activities = AuditLogSerializer(
        AuditLog.objects.filter(company=company).select_related("actor", "company").order_by("-at")[:8],
        many=True,
    ).data

    return Response({
        "company": CompanySerializer(company).data,
        "employees_count": employees_count,
        "branches_count": branches_count,
        "departments_count": departments_count,
        "warehouses_count": warehouses_count,
        "documents_count": documents_count,
        "roles_count": roles_count,
        "pending_invitations_count": pending_invitations_count,
        "partners_count": partners_count,
        "products_count": products_count,
        "import_requests_count": import_requests_count,
        "purchase_orders_count": purchase_orders_count,
        "sales_orders_count": sales_orders_count,
        "shipments_count": shipments_count,
        "role_distribution": role_distribution,
        "operations_chart": operations_chart,
        "recent_activities": recent_activities,
        "subscription": CompanySubscriptionSerializer(sub).data if sub else None,
    })


@api_view(["GET", "PATCH"])
@permission_classes([IsAuthenticated])
def company_settings_view(request):
    company, _ = ensure_company_context(request)
    if not company:
        return Response({"code": "company_inactive", "message": "No active company workspace.", "fields": {}}, status=403)
    setting, _ = CompanySetting.objects.get_or_create(company=company)
    if request.method == "GET":
        return Response(CompanySettingSerializer(setting).data)
    if not IsCompanyAdmin().has_permission(request, None):
        return Response({"code": "permission_denied", "message": "Only company admins can update settings.", "fields": {}}, status=403)
    with transaction.atomic():
        locked = CompanySetting.objects.select_for_update().get(pk=setting.pk)
        incoming_ver = request.data.get("version")
        if incoming_ver is not None and int(incoming_ver) != locked.version:
            raise ConflictError("Company settings were updated by another user.")
        ser = CompanySettingSerializer(locked, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        updated = ser.save(updated_by=request.user, version=locked.version + 1)
        log_action(company, request.user, "company.settings_updated", "company_setting", updated.id, after=CompanySettingSerializer(updated).data)
        return Response(CompanySettingSerializer(updated).data)


class CompanyBranchViewSet(viewsets.ModelViewSet):
    serializer_class = CompanyBranchSerializer
    permission_classes = [IsAuthenticated, RolePermission]
    allowed_roles = {"company_admin"}
    filterset_fields = ["status"]
    search_fields = ["name", "code", "email"]

    def get_queryset(self):
        company, _ = ensure_company_context(self.request)
        if not company:
            return CompanyBranch.objects.none()
        return CompanyBranch.objects.filter(company=company).select_related("manager").prefetch_related("warehouses", "departments")

    def perform_create(self, serializer):
        check_branch_limit(self.request.company)
        branch = serializer.save(company=self.request.company, created_by=self.request.user)
        log_action(self.request.company, self.request.user, "branch.created", "company_branch", branch.id, after={"code": branch.code, "name": branch.name})

    @transaction.atomic
    def perform_update(self, serializer):
        locked = CompanyBranch.objects.select_for_update().get(pk=self.get_object().pk, company=self.request.company)
        incoming = self.request.data.get("version")
        if incoming is not None and int(incoming) != locked.version:
            raise ConflictError("Branch was updated by another user.")
        serializer.instance = locked
        updated = serializer.save(version=locked.version + 1)
        log_action(self.request.company, self.request.user, "branch.updated", "company_branch", updated.id, after={"code": updated.code, "status": updated.status})


class DepartmentViewSet(viewsets.ModelViewSet):
    serializer_class = DepartmentSerializer
    permission_classes = [IsAuthenticated, RolePermission]
    allowed_roles = {"company_admin"}
    filterset_fields = ["status", "branch"]
    search_fields = ["name", "code"]

    def get_queryset(self):
        company, _ = ensure_company_context(self.request)
        if not company:
            return Department.objects.none()
        return Department.objects.filter(company=company).select_related("branch", "manager")

    def perform_create(self, serializer):
        dept = serializer.save(company=self.request.company, created_by=self.request.user)
        log_action(self.request.company, self.request.user, "department.created", "department", dept.id, after={"code": dept.code, "name": dept.name})

    @transaction.atomic
    def perform_update(self, serializer):
        locked = Department.objects.select_for_update().get(pk=self.get_object().pk, company=self.request.company)
        incoming = self.request.data.get("version")
        if incoming is not None and int(incoming) != locked.version:
            raise ConflictError("Department was updated by another user.")
        serializer.instance = locked
        updated = serializer.save(version=locked.version + 1)
        log_action(self.request.company, self.request.user, "department.updated", "department", updated.id, after={"code": updated.code, "status": updated.status})


class CompanyDocumentViewSet(viewsets.ModelViewSet):
    serializer_class = CompanyDocumentSerializer
    permission_classes = [IsAuthenticated, RolePermission]
    allowed_roles = {"company_admin"}
    filterset_fields = ["doc_type", "verified"]
    search_fields = ["title", "reference_no"]

    def get_queryset(self):
        company, _ = ensure_company_context(self.request)
        if not company:
            return CompanyDocument.objects.none()
        return CompanyDocument.objects.filter(company=company).select_related("verified_by", "attachment")

    def perform_create(self, serializer):
        doc = serializer.save(company=self.request.company, created_by=self.request.user)
        log_action(self.request.company, self.request.user, "company_document.created", "company_document", doc.id, after={"title": doc.title, "doc_type": doc.doc_type})

    @action(detail=True, methods=["post"], permission_classes=[IsPlatformSuperAdmin])
    def verify(self, request, pk=None):
        doc = CompanyDocument.objects.get(pk=pk)
        doc.verified = True
        doc.verified_by = request.user
        doc.verified_at = timezone.now()
        doc.save(update_fields=["verified", "verified_by", "verified_at", "updated_at"])
        return Response(CompanyDocumentSerializer(doc).data)
