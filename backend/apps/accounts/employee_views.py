from django.http import HttpResponse
import csv
import io
from django.db import transaction
from rest_framework import status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.audit.models import AuditLog
from apps.audit.services import log_action
from apps.audit.views import AuditLogSerializer
from apps.core.exceptions import ConflictError
from apps.core.permissions import HasDynamicPermission, IsCompanyAdmin, ensure_company_context
from apps.inventory.models import Warehouse
from .models import CompanyBranch, Department, EmployeeProfile, Permission, Role, User
from .serializers import (
    EmployeeCreateSerializer,
    EmployeeProfileSerializer,
    PermissionSerializer,
    RoleSerializer,
)
from .services import (
    clear_login_failures,
    create_employee_account,
    create_password_reset,
    ensure_default_permissions,
    revoke_user_sessions,
)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def permissions_catalog_view(request):
    """Returns all available module/action permissions (auto-seeds defaults)."""
    perms = ensure_default_permissions()
    return Response(PermissionSerializer(perms, many=True).data)


class RoleViewSet(viewsets.ModelViewSet):
    serializer_class = RoleSerializer
    permission_classes = [IsAuthenticated, HasDynamicPermission]
    permission_map = {
        "list": "role.manage",
        "retrieve": "role.manage",
        "create": "role.manage",
        "update": "role.manage",
        "partial_update": "role.manage",
        "destroy": "role.manage",
        "duplicate": "role.manage",
        "deactivate": "role.manage",
        "activate": "role.manage",
        "history": "role.manage",
    }
    filterset_fields = ["is_active", "data_scope", "department"]
    search_fields = ["name", "code", "description"]

    def get_queryset(self):
        company, _ = ensure_company_context(self.request)
        if not company:
            return Role.objects.none()
        return Role.objects.filter(company=company).select_related("department").prefetch_related("permissions", "employees")

    def create(self, request, *args, **kwargs):
        ensure_default_permissions()
        return super().create(request, *args, **kwargs)

    def update(self, request, *args, **kwargs):
        ensure_default_permissions()
        return super().update(request, *args, **kwargs)

    def perform_create(self, serializer):
        ensure_default_permissions()
        role = serializer.save(company=self.request.company, created_by=self.request.user)
        log_action(
            self.request.company,
            self.request.user,
            "role.created",
            "role",
            role.id,
            after={"name": role.name, "code": role.code, "data_scope": role.data_scope, "approval_limit": str(role.approval_limit)},
        )

    @transaction.atomic
    def perform_update(self, serializer):
        ensure_default_permissions()
        locked = Role.objects.select_for_update().get(pk=self.get_object().pk, company=self.request.company)
        incoming = self.request.data.get("version")
        if incoming is not None and int(incoming) != locked.version:
            raise ConflictError("Role was updated by another user.")
        before = RoleSerializer(locked, context={"request": self.request}).data
        serializer.instance = locked
        updated = serializer.save(version=locked.version + 1)
        log_action(
            self.request.company,
            self.request.user,
            "role.updated",
            "role",
            updated.id,
            before={"name": before["name"], "permission_codes": before["permission_codes"], "is_active": before["is_active"]},
            after={"name": updated.name, "permission_codes": list(updated.permissions.values_list("code", flat=True)), "is_active": updated.is_active},
        )

    @action(detail=True, methods=["post"])
    def duplicate(self, request, pk=None):
        src = self.get_object()
        base_code = f"{src.code}_copy"
        code = base_code
        idx = 2
        while Role.objects.filter(company=request.company, code=code).exists():
            code = f"{base_code}_{idx}"
            idx += 1
        cloned = Role.objects.create(
            company=request.company,
            name=f"{src.name} (Copy)",
            code=code,
            description=src.description,
            department=src.department,
            approval_limit=src.approval_limit,
            data_scope=src.data_scope,
            is_active=True,
            created_by=request.user,
        )
        cloned.permissions.set(src.permissions.all())
        log_action(request.company, request.user, "role.duplicated", "role", cloned.id, after={"source_role": src.code, "new_code": cloned.code})
        return Response(RoleSerializer(cloned, context={"request": request}).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def deactivate(self, request, pk=None):
        role = self.get_object()
        role.is_active = False
        role.save(update_fields=["is_active", "updated_at"])
        log_action(request.company, request.user, "role.deactivated", "role", role.id, after={"code": role.code})
        return Response(RoleSerializer(role, context={"request": request}).data)

    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        role = self.get_object()
        role.is_active = True
        role.save(update_fields=["is_active", "updated_at"])
        log_action(request.company, request.user, "role.activated", "role", role.id, after={"code": role.code})
        return Response(RoleSerializer(role, context={"request": request}).data)

    @action(detail=False, methods=["get"])
    def history(self, request):
        logs = (
            AuditLog.objects.filter(
                company=request.company,
                action__startswith="role.",
            )
            .select_related("actor")
            .order_by("-at")[:100]
        )
        return Response(AuditLogSerializer(logs, many=True).data)


class EmployeeViewSet(viewsets.ModelViewSet):
    serializer_class = EmployeeProfileSerializer
    permission_classes = [IsAuthenticated, HasDynamicPermission]
    permission_map = {
        "list": "employee.view",
        "retrieve": "employee.view",
        "create": "employee.manage",
        "update": "employee.manage",
        "partial_update": "employee.manage",
        "destroy": "employee.manage",
        "activate": "employee.manage",
        "deactivate": "employee.manage",
        "suspend": "employee.manage",
        "unlock": "employee.manage",
        "reset_password": "employee.manage",
        "revoke_sessions": "employee.manage",
        "activity": "employee.view",
        "effective_permissions": "employee.view",
        "export_csv": "employee.view",
    }
    filterset_fields = ["employment_status", "branch", "department"]
    search_fields = ["employee_no", "job_title", "membership__user__name", "membership__user__email"]
    http_method_names = ["get", "post", "patch", "put"]

    def get_queryset(self):
        company, _ = ensure_company_context(self.request)
        if not company:
            return EmployeeProfile.objects.none()
        return (
            EmployeeProfile.objects.filter(company=company)
            .select_related("membership", "membership__user", "branch", "department", "supervisor")
            .prefetch_related("roles", "roles__permissions", "warehouses")
        )

    def create(self, request, *args, **kwargs):
        ser = EmployeeCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        company = request.company

        branch = None
        if d.get("branch"):
            branch = CompanyBranch.objects.filter(pk=d["branch"], company=company).first()
            if not branch:
                raise ValidationError({"branch": ["Branch does not belong to your company."]})

        department = None
        if d.get("department"):
            department = Department.objects.filter(pk=d["department"], company=company).first()
            if not department:
                raise ValidationError({"department": ["Department does not belong to your company."]})

        supervisor = None
        if d.get("supervisor"):
            supervisor = User.objects.filter(pk=d["supervisor"], membership__company=company).first()
            if not supervisor:
                raise ValidationError({"supervisor": ["Supervisor does not belong to your company."]})

        roles = []
        if d.get("roles"):
            roles = list(Role.objects.filter(pk__in=d["roles"], company=company))
            if len(roles) != len(set(d["roles"])):
                raise ValidationError({"roles": ["One or more roles do not belong to your company."]})

        warehouses = []
        if d.get("warehouses"):
            warehouses = list(Warehouse.objects.filter(pk__in=d["warehouses"], company=company))
            if len(warehouses) != len(set(d["warehouses"])):
                raise ValidationError({"warehouses": ["One or more warehouses do not belong to your company."]})

        profile = create_employee_account(
            company=company,
            email=d["email"],
            name=d["name"],
            password=d["password"],
            base_role=d["base_role"],
            employee_no=d.get("employee_no", ""),
            phone=d.get("phone", ""),
            branch=branch,
            department=department,
            job_title=d.get("job_title", ""),
            supervisor=supervisor,
            date_joined=d.get("date_joined"),
            roles=roles,
            warehouses=warehouses,
        )
        # Save extended personal & employment attributes
        for field in (
            "alt_phone", "alt_email", "gender", "date_of_birth",
            "address", "city", "country", "employment_type", "probation_end_date",
        ):
            if field in d:
                setattr(profile, field, d[field])
        profile.save(update_fields=[
            "alt_phone", "alt_email", "gender", "date_of_birth",
            "address", "city", "country", "employment_type", "probation_end_date",
            "updated_at",
        ])
        log_action(
            company,
            request.user,
            "employee.created",
            "employee",
            profile.id,
            after={"email": profile.membership.user.email, "employee_no": profile.employee_no, "roles": [r.name for r in roles]},
        )
        return Response(EmployeeProfileSerializer(profile, context={"request": request}).data, status=status.HTTP_201_CREATED)

    @transaction.atomic
    def perform_update(self, serializer):
        locked = EmployeeProfile.objects.select_for_update().get(pk=self.get_object().pk, company=self.request.company)
        incoming = self.request.data.get("version")
        if incoming is not None and int(incoming) != locked.version:
            raise ConflictError("Employee record was updated by another user.")
        serializer.instance = locked
        updated = serializer.save(version=locked.version + 1)
        log_action(
            self.request.company,
            self.request.user,
            "employee.updated",
            "employee",
            updated.id,
            after={"employee_no": updated.employee_no, "employment_status": updated.employment_status, "roles": list(updated.roles.values_list("name", flat=True))},
        )

    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        profile = self.get_object()
        profile.employment_status = EmployeeProfile.EmploymentStatus.ACTIVE
        profile.membership.is_active = True
        profile.membership.user.is_active = True
        profile.membership.user.save(update_fields=["is_active"])
        profile.membership.save(update_fields=["is_active"])
        profile.save(update_fields=["employment_status", "updated_at"])
        log_action(request.company, request.user, "employee.activated", "employee", profile.id)
        return Response(EmployeeProfileSerializer(profile, context={"request": request}).data)

    @action(detail=True, methods=["post"])
    def deactivate(self, request, pk=None):
        profile = self.get_object()
        profile.employment_status = EmployeeProfile.EmploymentStatus.TERMINATED
        profile.membership.is_active = False
        profile.membership.save(update_fields=["is_active"])
        profile.save(update_fields=["employment_status", "updated_at"])
        revoked = revoke_user_sessions(profile.membership.user)
        log_action(request.company, request.user, "employee.deactivated", "employee", profile.id, after={"sessions_revoked": revoked})
        return Response({"detail": "Employee deactivated.", "sessions_revoked": revoked})

    @action(detail=True, methods=["post"])
    def suspend(self, request, pk=None):
        profile = self.get_object()
        profile.employment_status = EmployeeProfile.EmploymentStatus.SUSPENDED
        profile.membership.is_active = False
        profile.membership.save(update_fields=["is_active"])
        profile.save(update_fields=["employment_status", "updated_at"])
        revoked = revoke_user_sessions(profile.membership.user)
        log_action(request.company, request.user, "employee.suspended", "employee", profile.id, after={"sessions_revoked": revoked})
        return Response({"detail": "Employee suspended.", "sessions_revoked": revoked})

    @action(detail=True, methods=["post"])
    def unlock(self, request, pk=None):
        profile = self.get_object()
        clear_login_failures(profile.membership.user.email)
        if profile.employment_status == EmployeeProfile.EmploymentStatus.SUSPENDED:
            profile.employment_status = EmployeeProfile.EmploymentStatus.ACTIVE
            profile.save(update_fields=["employment_status", "updated_at"])
        if not profile.membership.is_active:
            profile.membership.is_active = True
            profile.membership.save(update_fields=["is_active"])
        log_action(request.company, request.user, "employee.unlocked", "employee", profile.id)
        return Response({"detail": "Employee account unlocked."})

    @action(detail=True, methods=["post"], url_path="reset-password")
    def reset_password(self, request, pk=None):
        profile = self.get_object()
        create_password_reset(profile.membership.user.email)
        log_action(request.company, request.user, "employee.password_reset_initiated", "employee", profile.id)
        return Response({"detail": "Password reset instructions generated for employee."})

    @action(detail=True, methods=["post"], url_path="revoke-sessions")
    def revoke_sessions(self, request, pk=None):
        profile = self.get_object()
        revoked = revoke_user_sessions(profile.membership.user)
        log_action(request.company, request.user, "employee.sessions_revoked", "employee", profile.id, after={"sessions_revoked": revoked})
        return Response({"detail": f"Revoked {revoked} active session(s).", "sessions_revoked": revoked})

    @action(detail=True, methods=["get"])
    def activity(self, request, pk=None):
        profile = self.get_object()
        logs = AuditLog.objects.filter(company=request.company, actor=profile.membership.user).select_related("actor")[:50]
        return Response(AuditLogSerializer(logs, many=True).data)

    @action(detail=True, methods=["get"], url_path="effective-permissions")
    def effective_permissions(self, request, pk=None):
        profile = self.get_object()
        active_roles = profile.roles.filter(is_active=True).prefetch_related("permissions")
        perm_codes = sorted({p.code for r in active_roles for p in r.permissions.all()})
        scopes = sorted({r.data_scope for r in active_roles})
        limits = [r.approval_limit for r in active_roles]
        unlimited = any(l is None for l in limits) if limits else False
        max_limit = None if unlimited else (str(max(limits)) if limits else None)
        return Response({
            "employee_id": str(profile.id),
            "employee_name": profile.membership.user.name,
            "base_role": profile.membership.role,
            "active_roles": [{"id": str(r.id), "name": r.name, "code": r.code, "data_scope": r.data_scope} for r in active_roles],
            "permission_codes": perm_codes,
            "data_scopes": scopes,
            "max_approval_limit": max_limit,
            "unlimited_approval": unlimited,
            "warehouses": list(profile.warehouses.values("id", "name", "code")),
        })

    @action(detail=False, methods=["get"], url_path="export-csv")
    def export_csv(self, request):
        qs = self.get_queryset()
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["Employee No", "Name", "Email", "Job Title", "Branch", "Department", "Employment Status", "Roles", "Date Joined"])
        for emp in qs:
            writer.writerow([
                emp.employee_no,
                emp.membership.user.name,
                emp.membership.user.email,
                emp.job_title,
                emp.branch.name if emp.branch else "",
                emp.department.name if emp.department else "",
                emp.employment_status,
                ", ".join(r.name for r in emp.roles.all()),
                str(emp.date_joined) if emp.date_joined else "",
            ])
        resp = HttpResponse(buf.getvalue(), content_type="text/csv")
        resp["Content-Disposition"] = 'attachment; filename="employees.csv"'
        return resp
