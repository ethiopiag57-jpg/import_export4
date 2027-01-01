import csv
import io
from django.contrib.sessions.models import Session
from django.db import transaction
from django.db.models import Sum
from django.http import HttpResponse
from django.utils import timezone
import openpyxl
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.audit.models import AuditLog
from apps.audit.services import log_action
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.permissions import IsPlatformAdmin, IsPlatformSuperAdmin, ensure_company_context
from apps.documents.models import Attachment
from .models import (
    Company,
    CompanyRegistration,
    CompanySetting,
    CompanySubscription,
    PlatformModule,
    PlatformSetting,
    SubscriptionPlan,
    SupportTicket,
    TwoFactorDevice,
    User,
)
from .services import revoke_user_sessions

DEFAULT_PLATFORM_MODULES = [
    ("import", "Import Management", "Import requests, approvals, customs clearance", "package", 1),
    ("export", "Export Management", "Buyer inquiries, export orders, packing, proceeds", "ship", 2),
    ("procurement", "Procurement", "Purchase requests, RFQs, supplier offers, POs", "shopping-cart", 3),
    ("sales", "Sales", "Quotations, proforma invoices, sales orders", "file-text", 4),
    ("logistics", "Logistics & Transport", "Sea, air, rail, road & multimodal tracking", "truck", 5),
    ("cargo", "Cargo Calculation", "CBM, weight & container loading engine", "calculator", 6),
    ("warehouse", "Warehouse & Inventory", "Warehouses, locations, stock ledger, counts", "boxes", 7),
    ("finance", "Finance & LC", "Letters of credit, maker-checker payments, FX", "wallet", 8),
    ("accounting", "Accounting", "COA, fiscal periods, journals, P&L, balance sheet", "book-open", 9),
    ("reporting", "Reporting & Analytics", "Operational, financial & exportable BI reports", "bar-chart", 10),
    ("documents", "Document Management", "Private uploads, PDFs, sequences, country rules", "folder", 11),
    ("integrations", "External Integrations", "Banks, carriers, customs & messaging hooks", "zap", 12),
]


class PlatformModuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlatformModule
        fields = ["id", "code", "name", "description", "icon", "is_enabled", "dependencies", "config", "sort_order", "updated_at"]
        read_only_fields = ["id", "updated_at"]


class PlatformModuleViewSet(viewsets.ModelViewSet):
    serializer_class = PlatformModuleSerializer
    permission_classes = [IsPlatformAdmin]

    def get_queryset(self):
        return PlatformModule.objects.all()

    @action(detail=False, methods=["post"], url_path="seed-defaults")
    def seed_defaults(self, request):
        created = 0
        for code, name, desc, icon, order in DEFAULT_PLATFORM_MODULES:
            _, was = PlatformModule.objects.get_or_create(
                code=code,
                defaults={"name": name, "description": desc, "icon": icon, "sort_order": order, "is_enabled": True},
            )
            if was:
                created += 1
        return Response({"created": created, "total": PlatformModule.objects.count()})

    @action(detail=True, methods=["post"], permission_classes=[IsPlatformSuperAdmin])
    def toggle(self, request, pk=None):
        mod = self.get_object()
        mod.is_enabled = not mod.is_enabled
        mod.save(update_fields=["is_enabled", "updated_at"])
        return Response(PlatformModuleSerializer(mod).data)

    @action(detail=False, methods=["get"])
    def matrix(self, request):
        if not PlatformModule.objects.exists():
            self.seed_defaults(request)
        modules = PlatformModuleSerializer(PlatformModule.objects.all(), many=True).data
        plans = [
            {
                "id": str(p.id),
                "code": p.code,
                "name": p.name,
                "is_active": p.is_active,
                "features": p.features or {},
            }
            for p in SubscriptionPlan.objects.all().order_by("monthly_price")
        ]
        companies = []
        for c in Company.objects.select_related("subscription", "subscription__plan", "settings").all().order_by("name"):
            sub = getattr(c, "subscription", None)
            plan = sub.plan if sub and sub.plan_id else None
            setting = getattr(c, "settings", None)
            overrides = (setting.extra or {}).get("module_overrides", {}) if setting and isinstance(setting.extra, dict) else {}
            companies.append({
                "id": str(c.id),
                "name": c.name,
                "status": c.status,
                "plan_id": str(plan.id) if plan else None,
                "plan_name": plan.name if plan else "Default (Unrestricted)",
                "plan_features": (plan.features or {}) if plan else {},
                "module_overrides": overrides,
            })
        return Response({"modules": modules, "plans": plans, "companies": companies})

    @action(detail=False, methods=["post"], url_path="set-plan-feature", permission_classes=[IsPlatformSuperAdmin])
    def set_plan_feature(self, request):
        plan_id = request.data.get("plan_id")
        module_code = (request.data.get("module_code") or "").strip()
        enabled = bool(request.data.get("enabled", True))
        plan = SubscriptionPlan.objects.filter(pk=plan_id).first()
        if not plan or not module_code:
            return Response({"code": "invalid_input", "message": "plan_id and module_code are required.", "fields": {}}, status=400)
        features = dict(plan.features or {})
        features[module_code] = enabled
        plan.features = features
        plan.save(update_fields=["features", "updated_at"])
        return Response({"plan_id": str(plan.id), "module_code": module_code, "enabled": enabled, "features": plan.features})

    @action(detail=False, methods=["post"], url_path="set-company-module", permission_classes=[IsPlatformSuperAdmin])
    def set_company_module(self, request):
        company_id = request.data.get("company_id")
        module_code = (request.data.get("module_code") or "").strip()
        state = (request.data.get("state") or "default").strip().lower()
        company = Company.objects.filter(pk=company_id).first()
        if not company or not module_code or state not in ("default", "enabled", "disabled"):
            return Response({"code": "invalid_input", "message": "company_id, module_code, and state (default|enabled|disabled) are required.", "fields": {}}, status=400)
        setting, _ = CompanySetting.objects.get_or_create(company=company, defaults={"updated_by": request.user})
        extra = dict(setting.extra or {})
        overrides = dict(extra.get("module_overrides") or {})
        if state == "default":
            overrides.pop(module_code, None)
        else:
            overrides[module_code] = state == "enabled"
        extra["module_overrides"] = overrides
        setting.extra = extra
        setting.updated_by = request.user
        setting.save(update_fields=["extra", "updated_by", "updated_at"])
        log_action(company, request.user, "platform.company_module_updated", "company", company.id, after={"module": module_code, "state": state})
        return Response({"company_id": str(company.id), "module_code": module_code, "state": state, "module_overrides": overrides})


class PlatformSettingSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlatformSetting
        fields = [
            "id", "platform_name", "default_language", "supported_languages",
            "default_timezone", "supported_currencies", "maintenance_mode", "maintenance_message",
            "password_min_length", "login_max_attempts", "session_timeout_seconds",
            "smtp_host", "sms_provider", "storage_backend", "updated_at", "version",
        ]
        read_only_fields = ["id", "updated_at"]


@api_view(["GET", "PATCH"])
@permission_classes([IsPlatformAdmin])
def platform_settings_view(request):
    setting, _ = PlatformSetting.objects.get_or_create(
        defaults={
            "supported_languages": ["en", "am"],
            "supported_currencies": ["ETB", "USD", "EUR", "GBP"],
        }
    )
    if request.method == "GET":
        return Response(PlatformSettingSerializer(setting).data)
    if not request.user.is_superuser:
        return Response({"code": "permission_denied", "message": "Only Super Admin can change platform settings.", "fields": {}}, status=403)
    with transaction.atomic():
        locked = PlatformSetting.objects.select_for_update().get(pk=setting.pk)
        incoming = request.data.get("version")
        if incoming is not None and int(incoming) != locked.version:
            raise ConflictError("Platform settings were updated by another admin.")
        ser = PlatformSettingSerializer(locked, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        updated = ser.save(updated_by=request.user, version=locked.version + 1)
        return Response(PlatformSettingSerializer(updated).data)


@api_view(["GET"])
@permission_classes([IsPlatformAdmin])
def platform_security_view(request):
    recent_logins = AuditLog.objects.filter(action__in=["auth.login", "auth.logout", "auth.2fa_enabled"]).select_related("actor", "company")[:30]
    active_sessions = Session.objects.filter(expire_date__gte=timezone.now()).count()
    two_fa_enabled = TwoFactorDevice.objects.filter(is_enabled=True).count()
    total_users = User.objects.filter(is_active=True).count()
    super_admins = User.objects.filter(is_superuser=True, is_active=True).values("id", "email", "name", "last_login")
    return Response({
        "active_sessions": active_sessions,
        "total_active_users": total_users,
        "two_factor_enabled_users": two_fa_enabled,
        "super_admins": [
            {"id": str(u["id"]), "email": u["email"], "name": u["name"], "last_login": u["last_login"].isoformat() if u["last_login"] else None}
            for u in super_admins
        ],
        "recent_security_events": [
            {
                "id": str(a.id),
                "actor_email": a.actor.email if a.actor_id else "system",
                "company_name": a.company.name if a.company_id else "Platform",
                "action": a.action,
                "request_id": a.request_id,
                "at": a.at.isoformat(),
            }
            for a in recent_logins
        ],
    })


@api_view(["POST"])
@permission_classes([IsPlatformSuperAdmin])
def platform_revoke_user_sessions_view(request):
    user_id = request.data.get("user_id")
    user = User.objects.filter(pk=user_id).first()
    if not user:
        return Response({"code": "not_found", "message": "User not found.", "fields": {}}, status=404)
    revoked = revoke_user_sessions(user)
    return Response({"detail": f"Revoked {revoked} session(s) for {user.email}.", "sessions_revoked": revoked})


class SupportTicketSerializer(serializers.ModelSerializer):
    company_name = serializers.CharField(source="company.name", read_only=True)
    created_by_email = serializers.EmailField(source="created_by.email", read_only=True)
    assigned_to_email = serializers.EmailField(source="assigned_to.email", read_only=True, default=None)

    class Meta:
        model = SupportTicket
        fields = [
            "id", "number", "company", "company_name", "created_by", "created_by_email",
            "assigned_to", "assigned_to_email", "subject", "description",
            "priority", "status", "messages", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "number", "company", "created_by", "messages", "created_at", "updated_at"]


class PlatformSupportTicketViewSet(viewsets.ModelViewSet):
    serializer_class = SupportTicketSerializer
    permission_classes = [IsPlatformAdmin]
    allow_support_write = True
    filterset_fields = ["status", "priority", "company"]
    search_fields = ["number", "subject", "company__name"]

    def get_queryset(self):
        return SupportTicket.objects.select_related("company", "created_by", "assigned_to").all()

    @action(detail=True, methods=["post"])
    def reply(self, request, pk=None):
        ticket = self.get_object()
        text = (request.data.get("message") or "").strip()
        if not text:
            raise BusinessRuleError("Reply message cannot be empty.")
        msgs = list(ticket.messages or [])
        msgs.append({"sender": request.user.email, "role": "support", "message": text, "at": timezone.now().isoformat()})
        ticket.messages = msgs
        if ticket.status == SupportTicket.Status.NEW:
            ticket.status = SupportTicket.Status.IN_PROGRESS
        ticket.save(update_fields=["messages", "status", "updated_at"])
        return Response(SupportTicketSerializer(ticket).data)

    @action(detail=True, methods=["post"], url_path="set-status")
    def set_status(self, request, pk=None):
        ticket = self.get_object()
        new_status = request.data.get("status", "")
        if new_status not in {c[0] for c in SupportTicket.Status.choices}:
            raise BusinessRuleError("Invalid ticket status.")
        ticket.status = new_status
        ticket.save(update_fields=["status", "updated_at"])
        return Response(SupportTicketSerializer(ticket).data)


class CompanySupportTicketViewSet(viewsets.ModelViewSet):
    serializer_class = SupportTicketSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["status", "priority"]

    def get_queryset(self):
        company, _ = ensure_company_context(self.request)
        if not company:
            return SupportTicket.objects.none()
        return SupportTicket.objects.filter(company=company).select_related("company", "created_by", "assigned_to")

    def perform_create(self, serializer):
        company, _ = ensure_company_context(self.request)
        num = f"TKT-{SupportTicket.objects.count() + 1:05d}"
        serializer.save(
            company=company,
            created_by=self.request.user,
            number=num,
            messages=[{"sender": self.request.user.email, "role": "company", "message": self.request.data.get("description", ""), "at": timezone.now().isoformat()}],
        )


@api_view(["GET"])
@permission_classes([IsPlatformAdmin])
def platform_reports_view(request, name: str):
    fmt = (request.query_params.get("export") or "json").lower()
    if name == "companies":
        headers = ["Name", "Country", "TIN", "Currency", "Status", "Created"]
        rows = [[c.name, c.country, c.tin, c.base_currency, c.status, str(c.created_at.date())] for c in Company.objects.all()[:500]]
    elif name == "registrations":
        headers = ["Company", "TIN", "Admin Email", "Status", "Submitted"]
        rows = [[r.company_name, r.tin, r.admin_email, r.status, str(r.created_at.date())] for r in CompanyRegistration.objects.all()[:500]]
    elif name == "subscriptions":
        headers = ["Company", "Plan", "Status", "Starts", "Ends"]
        rows = [[s.company.name, s.plan.name, s.status, str(s.starts_at), str(s.ends_at or "—")] for s in CompanySubscription.objects.select_related("company", "plan")[:500]]
    elif name == "users":
        headers = ["Email", "Name", "Superuser", "Staff", "Active"]
        rows = [[u.email, u.name, str(u.is_superuser), str(u.is_staff), str(u.is_active)] for u in User.objects.all()[:500]]
    elif name == "storage":
        headers = ["Company", "Files", "Storage Bytes"]
        rows = []
        for c in Company.objects.all()[:500]:
            qs = Attachment.objects.filter(company=c)
            rows.append([c.name, qs.count(), qs.aggregate(t=Sum("size_bytes"))["t"] or 0])
    else:
        return Response({"code": "not_found", "message": f"Unknown platform report '{name}'.", "fields": {}}, status=404)

    if fmt == "csv":
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(headers)
        w.writerows(rows)
        resp = HttpResponse(buf.getvalue(), content_type="text/csv; charset=utf-8")
        resp["Content-Disposition"] = f'attachment; filename="platform-{name}.csv"'
        return resp
    if fmt == "xlsx":
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(headers)
        for r in rows:
            ws.append(r)
        out = io.BytesIO()
        wb.save(out)
        resp = HttpResponse(out.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        resp["Content-Disposition"] = f'attachment; filename="platform-{name}.xlsx"'
        return resp
    return Response({"name": name, "headers": headers, "rows": rows, "count": len(rows)})
