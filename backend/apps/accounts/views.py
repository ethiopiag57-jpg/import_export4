from django.contrib.auth import authenticate, login, logout
from django.db import transaction
from django.middleware.csrf import get_token
from rest_framework import status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from apps.audit.services import log_action
from apps.core.crypto import decrypt_value
from apps.core.exceptions import ConflictError
from apps.core.permissions import IsCompanyAdmin
from .models import Company, Invitation, Membership, RoleChoices, TwoFactorDevice, User
from .serializers import (
    CompanySerializer,
    InvitationAcceptSerializer,
    InvitationSerializer,
    LoginSerializer,
    MembershipUpdateSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    TwoFactorVerifySerializer,
    UserSummarySerializer,
)
from .services import (
    accept_invitation,
    check_employee_limit,
    clear_login_failures,
    confirm_password_reset,
    create_invitation,
    create_password_reset,
    is_login_locked,
    record_login_failure,
    setup_two_factor,
    verify_totp,
    verify_user_two_factor,
)


@api_view(["GET"])
@permission_classes([AllowAny])
def csrf_view(request):
    return Response({"csrfToken": get_token(request)})


@api_view(["POST"])
@permission_classes([AllowAny])
def login_view(request):
    serializer = LoginSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    email = serializer.validated_data["email"].lower().strip()
    password = serializer.validated_data["password"]
    totp_code = serializer.validated_data.get("totp_code", "")

    if is_login_locked(email):
        return Response(
            {"code": "account_locked", "message": "Too many failed attempts. Try again later.", "fields": {}},
            status=status.HTTP_429_TOO_MANY_REQUESTS,
        )

    user = authenticate(request, username=email, password=password)
    if user is None or not user.is_active:
        record_login_failure(email)
        return Response(
            {"code": "invalid_credentials", "message": "Invalid email or password.", "fields": {}},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    membership = getattr(user, "membership", None)
    if not membership or not membership.is_active:
        if not user.is_superuser and not user.is_staff:
            return Response(
                {"code": "no_membership", "message": "Your account is not active in any company.", "fields": {}},
                status=status.HTTP_403_FORBIDDEN,
            )
    elif membership.company.status != Company.Status.ACTIVE and not user.is_superuser:
        return Response(
            {"code": "company_suspended", "message": "Your company workspace is not active. Contact platform support.", "fields": {}},
            status=status.HTTP_403_FORBIDDEN,
        )

    tf = TwoFactorDevice.objects.filter(user=user, is_enabled=True).first()
    if tf:
        if not totp_code:
            return Response(
                {"code": "two_factor_required", "message": "Enter your authenticator or recovery code.", "fields": {"totp_code": ["Required"]}},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        if not verify_user_two_factor(user, totp_code):
            record_login_failure(email)
            return Response(
                {"code": "invalid_two_factor", "message": "Invalid two-factor code.", "fields": {}},
                status=status.HTTP_401_UNAUTHORIZED,
            )

    clear_login_failures(email)
    login(request, user)
    if membership and membership.company_id:
        log_action(membership.company, user, "auth.login", "user", user.id, after={"email": user.email})
    return Response({
        "user": UserSummarySerializer(user).data,
        "csrfToken": get_token(request),
    })


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def logout_view(request):
    if getattr(request, "company", None):
        log_action(request.company, request.user, "auth.logout", "user", request.user.id)
    logout(request)
    return Response({"detail": "Logged out."})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def me_view(request):
    data = UserSummarySerializer(request.user).data
    company = getattr(request, "company", None)
    data["company"] = CompanySerializer(company).data if company else None
    if company:
        from .models import PlatformModule
        from .services import get_active_subscription, has_feature_access
        sub = get_active_subscription(company)
        data["plan_name"] = sub.plan.name if sub and sub.plan_id else None
        codes = list(PlatformModule.objects.values_list("code", flat=True))
        if not codes:
            codes = [
                "import", "export", "procurement", "sales", "logistics",
                "cargo", "warehouse", "finance", "accounting", "reporting",
                "documents", "integrations",
            ]
        data["enabled_modules"] = {code: has_feature_access(company, code) for code in codes}
    else:
        data["plan_name"] = None
        data["enabled_modules"] = {}
    data["csrfToken"] = get_token(request)
    return Response(data)


@api_view(["POST"])
@permission_classes([AllowAny])
def password_reset_request_view(request):
    serializer = PasswordResetRequestSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    create_password_reset(serializer.validated_data["email"])
    # Always return identical response to avoid user enumeration
    return Response({"detail": "If an account exists for that email, a reset link has been sent."})


@api_view(["POST"])
@permission_classes([AllowAny])
def password_reset_confirm_view(request):
    serializer = PasswordResetConfirmSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    ok = confirm_password_reset(
        serializer.validated_data["token"],
        serializer.validated_data["new_password"],
    )
    if not ok:
        return Response(
            {"code": "invalid_token", "message": "Reset link is invalid or expired.", "fields": {}},
            status=status.HTTP_400_BAD_REQUEST,
        )
    return Response({"detail": "Password has been reset. You can now log in."})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def two_factor_setup_view(request):
    _, secret, recovery_codes = setup_two_factor(request.user)
    return Response({
        "secret": secret,
        "otpauth_uri": f"otpauth://totp/TDocs:{request.user.email}?secret={secret}&issuer=TDocs",
        "recovery_codes": recovery_codes,
    })


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def two_factor_enable_view(request):
    serializer = TwoFactorVerifySerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    device = TwoFactorDevice.objects.filter(user=request.user).first()
    if not device:
        return Response(
            {"code": "not_setup", "message": "Set up two-factor authentication first.", "fields": {}},
            status=status.HTTP_400_BAD_REQUEST,
        )
    secret = decrypt_value(device.secret_encrypted)
    if not verify_totp(secret, serializer.validated_data["code"]):
        return Response(
            {"code": "invalid_code", "message": "Invalid verification code.", "fields": {}},
            status=status.HTTP_400_BAD_REQUEST,
        )
    device.is_enabled = True
    device.save(update_fields=["is_enabled"])
    if getattr(request, "company", None):
        log_action(request.company, request.user, "auth.2fa_enabled", "user", request.user.id)
    return Response({"detail": "Two-factor authentication enabled."})


@api_view(["GET", "PATCH"])
@permission_classes([IsAuthenticated])
def company_view(request):
    company = getattr(request, "company", None)
    if not company:
        return Response({"code": "not_found", "message": "No company assigned.", "fields": {}}, status=404)
    if request.method == "GET":
        return Response(CompanySerializer(company).data)
    if not IsCompanyAdmin().has_permission(request, None):
        return Response({"code": "permission_denied", "message": "Only company admins can update company settings.", "fields": {}}, status=403)
    with transaction.atomic():
        locked = Company.objects.select_for_update().get(pk=company.pk)
        incoming_ver = request.data.get("version")
        if incoming_ver is not None and int(incoming_ver) != locked.version:
            raise ConflictError("Company settings were updated by another user.")
        before = CompanySerializer(locked).data
        serializer = CompanySerializer(locked, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = serializer.save(version=locked.version + 1)
        log_action(updated, request.user, "company.updated", "company", updated.id, before=before, after=CompanySerializer(updated).data)
        return Response(CompanySerializer(updated).data)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def roles_view(request):
    return Response([{"value": v, "label": l} for v, l in RoleChoices.choices])


class UserViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = UserSummarySerializer
    permission_classes = [IsAuthenticated, IsCompanyAdmin]

    def get_queryset(self):
        company = getattr(self.request, "company", None)
        if not company:
            return User.objects.none()
        return User.objects.select_related("membership", "membership__company", "two_factor").filter(
            membership__company=company
        ).order_by("email")

    @action(detail=True, methods=["patch"], url_path="membership")
    def update_membership(self, request, pk=None):
        user = self.get_object()
        membership = user.membership
        before = {"role": membership.role, "is_active": membership.is_active}
        serializer = MembershipUpdateSerializer(membership, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = serializer.save()
        log_action(
            request.company,
            request.user,
            "user.membership_updated",
            "user",
            user.id,
            before=before,
            after={"role": updated.role, "is_active": updated.is_active},
        )
        return Response(UserSummarySerializer(user).data)


class InvitationViewSet(viewsets.ModelViewSet):
    serializer_class = InvitationSerializer
    permission_classes = [IsAuthenticated, IsCompanyAdmin]
    http_method_names = ["get", "post", "delete"]

    def get_queryset(self):
        company = getattr(self.request, "company", None)
        if not company:
            return Invitation.objects.none()
        return Invitation.objects.filter(company=company).select_related("invited_by")

    def create(self, request, *args, **kwargs):
        check_employee_limit(request.company)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        inv, _raw_token = create_invitation(
            company=request.company,
            email=serializer.validated_data["email"],
            role=serializer.validated_data["role"],
            invited_by=request.user,
        )
        log_action(
            request.company,
            request.user,
            "invitation.created",
            "invitation",
            inv.id,
            after={"email": inv.email, "role": inv.role},
        )
        return Response(InvitationSerializer(inv).data, status=status.HTTP_201_CREATED)


@api_view(["POST"])
@permission_classes([AllowAny])
def invitation_accept_view(request):
    serializer = InvitationAcceptSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    user = accept_invitation(
        serializer.validated_data["token"],
        serializer.validated_data["name"],
        serializer.validated_data["password"],
    )
    if not user:
        return Response(
            {"code": "invalid_invitation", "message": "Invitation is invalid or expired.", "fields": {}},
            status=status.HTTP_400_BAD_REQUEST,
        )
    return Response({"user": UserSummarySerializer(user).data}, status=status.HTTP_201_CREATED)
