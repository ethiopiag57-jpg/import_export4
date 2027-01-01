from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .models import (
    Company,
    CompanyBranch,
    CompanyDocument,
    CompanyRegistration,
    CompanySetting,
    CompanySubscription,
    Department,
    EmployeeProfile,
    Invitation,
    Membership,
    Permission,
    Role,
    RoleChoices,
    SubscriptionPlan,
    User,
)


class CompanySerializer(serializers.ModelSerializer):
    subscription_plan = serializers.SerializerMethodField()
    subscription_status = serializers.SerializerMethodField()
    employee_count = serializers.SerializerMethodField()
    branch_count = serializers.SerializerMethodField()

    class Meta:
        model = Company
        fields = [
            "id", "name", "registration_no", "business_type", "address", "country", "email", "phone",
            "base_currency", "supported_currencies", "fiscal_year_start_month",
            "status", "suspended_reason", "suspended_at",
            "bin", "erc_no", "erc_date", "irc_no", "irc_date",
            "tin", "trade_licence_no", "trade_licence_expiry", "nbe_account_no",
            "logo_file_key", "signature_name", "po_approval_limit", "misc_cost_approval_limit",
            "subscription_plan", "subscription_status", "employee_count", "branch_count",
            "version", "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "status", "suspended_reason", "suspended_at",
            "subscription_plan", "subscription_status", "employee_count", "branch_count",
            "created_at", "updated_at",
        ]

    def get_subscription_plan(self, obj):
        sub = getattr(obj, "subscription", None)
        return sub.plan.name if sub and sub.plan_id else None

    def get_subscription_status(self, obj):
        sub = getattr(obj, "subscription", None)
        return sub.status if sub else None

    def get_employee_count(self, obj):
        return obj.memberships.filter(is_active=True).count()

    def get_branch_count(self, obj):
        return obj.branches.count()


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)
    totp_code = serializers.CharField(required=False, allow_blank=True, write_only=True)


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    token = serializers.CharField()
    new_password = serializers.CharField(write_only=True)

    def validate_new_password(self, value):
        validate_password(value)
        return value


class TwoFactorVerifySerializer(serializers.Serializer):
    code = serializers.CharField(max_length=16)


class UserSummarySerializer(serializers.ModelSerializer):
    role = serializers.SerializerMethodField()
    company_id = serializers.SerializerMethodField()
    company_name = serializers.SerializerMethodField()
    company_status = serializers.SerializerMethodField()
    membership_active = serializers.SerializerMethodField()
    two_factor_enabled = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id", "email", "name", "is_active", "is_staff", "is_superuser", "role",
            "company_id", "company_name", "company_status", "membership_active", "two_factor_enabled",
            "created_at",
        ]
        read_only_fields = [
            "id", "email", "is_staff", "is_superuser", "created_at",
            "company_id", "company_name", "company_status", "two_factor_enabled",
        ]

    def get_role(self, obj):
        m = getattr(obj, "membership", None)
        return m.role if m else None

    def get_company_id(self, obj):
        m = getattr(obj, "membership", None)
        return str(m.company_id) if m else None

    def get_company_name(self, obj):
        m = getattr(obj, "membership", None)
        return m.company.name if m else None

    def get_company_status(self, obj):
        m = getattr(obj, "membership", None)
        return m.company.status if m else None

    def get_membership_active(self, obj):
        m = getattr(obj, "membership", None)
        return bool(m and m.is_active)

    def get_two_factor_enabled(self, obj):
        tf = getattr(obj, "two_factor", None)
        return bool(tf and tf.is_enabled)


class MembershipUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Membership
        fields = ["role", "is_active"]


class InvitationSerializer(serializers.ModelSerializer):
    invited_by_email = serializers.EmailField(source="invited_by.email", read_only=True)

    class Meta:
        model = Invitation
        fields = ["id", "email", "role", "invited_by_email", "expires_at", "accepted_at", "created_at"]
        read_only_fields = ["id", "invited_by_email", "expires_at", "accepted_at", "created_at"]


class InvitationAcceptSerializer(serializers.Serializer):
    token = serializers.CharField()
    name = serializers.CharField(max_length=255)
    password = serializers.CharField(write_only=True)

    def validate_password(self, value):
        validate_password(value)
        return value


class RoleListSerializer(serializers.Serializer):
    value = serializers.CharField()
    label = serializers.CharField()


class SubscriptionPlanSerializer(serializers.ModelSerializer):
    active_companies = serializers.SerializerMethodField()

    class Meta:
        model = SubscriptionPlan
        fields = [
            "id", "code", "name", "description",
            "max_employees", "max_branches", "max_storage_mb",
            "max_monthly_transactions", "api_rate_limit",
            "features", "monthly_price", "annual_price", "trial_days", "billing_interval", "currency",
            "is_active", "sort_order", "active_companies",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "active_companies", "created_at", "updated_at"]

    def get_active_companies(self, obj):
        return obj.subscriptions.filter(status__in=["trial", "active"]).count()


class CompanySubscriptionSerializer(serializers.ModelSerializer):
    company_name = serializers.CharField(source="company.name", read_only=True)
    plan_name = serializers.CharField(source="plan.name", read_only=True)
    plan_code = serializers.CharField(source="plan.code", read_only=True)
    max_employees = serializers.IntegerField(source="plan.max_employees", read_only=True)
    max_branches = serializers.IntegerField(source="plan.max_branches", read_only=True)
    features = serializers.JSONField(source="plan.features", read_only=True)

    class Meta:
        model = CompanySubscription
        fields = [
            "id", "company", "company_name", "plan", "plan_name", "plan_code",
            "max_employees", "max_branches", "features",
            "status", "starts_at", "ends_at", "notes", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class CompanyRegistrationSerializer(serializers.ModelSerializer):
    requested_plan_name = serializers.CharField(source="requested_plan.name", read_only=True, default=None)
    reviewed_by_email = serializers.EmailField(source="reviewed_by.email", read_only=True, default=None)
    approved_company_name = serializers.CharField(source="approved_company.name", read_only=True, default=None)

    class Meta:
        model = CompanyRegistration
        fields = [
            "id", "company_name", "registration_no", "business_type",
            "tin", "trade_licence_no", "country", "base_currency", "address",
            "company_email", "company_phone", "admin_name", "admin_email",
            "requested_plan", "requested_plan_name", "documents",
            "status", "review_reason", "history",
            "reviewed_by", "reviewed_by_email", "reviewed_at",
            "approved_company", "approved_company_name",
            "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "status", "review_reason", "history",
            "reviewed_by", "reviewed_by_email", "reviewed_at",
            "approved_company", "approved_company_name",
            "created_at", "updated_at",
        ]


class CompanyRegistrationDecisionSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True, default="")
    plan_id = serializers.UUIDField(required=False, allow_null=True)
    admin_password = serializers.CharField(required=False, allow_blank=True, write_only=True)


class CompanyBranchSerializer(serializers.ModelSerializer):
    manager_email = serializers.EmailField(source="manager.email", read_only=True, default=None)
    department_count = serializers.SerializerMethodField()

    class Meta:
        model = CompanyBranch
        fields = [
            "id", "name", "code", "address", "phone", "email",
            "manager", "manager_email", "warehouses", "status",
            "department_count", "version", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "department_count", "created_at", "updated_at"]

    def get_department_count(self, obj):
        return obj.departments.count()

    def validate_manager(self, value):
        if value is None:
            return value
        company = self.context.get("request").company
        m = getattr(value, "membership", None)
        if not m or m.company_id != company.id:
            raise serializers.ValidationError("Manager must belong to your company.")
        return value

    def validate_warehouses(self, value):
        company = self.context.get("request").company
        for wh in value:
            if wh.company_id != company.id:
                raise serializers.ValidationError("All warehouses must belong to your company.")
        return value


class DepartmentSerializer(serializers.ModelSerializer):
    branch_name = serializers.CharField(source="branch.name", read_only=True, default=None)
    manager_email = serializers.EmailField(source="manager.email", read_only=True, default=None)

    class Meta:
        model = Department
        fields = [
            "id", "branch", "branch_name", "name", "code", "description",
            "manager", "manager_email", "status", "version", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_branch(self, value):
        if value is None:
            return value
        company = self.context.get("request").company
        if value.company_id != company.id:
            raise serializers.ValidationError("Branch must belong to your company.")
        return value

    def validate_manager(self, value):
        if value is None:
            return value
        company = self.context.get("request").company
        m = getattr(value, "membership", None)
        if not m or m.company_id != company.id:
            raise serializers.ValidationError("Manager must belong to your company.")
        return value


class CompanySettingSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompanySetting
        fields = [
            "id", "financial_settings", "document_numbering", "approval_policies",
            "extra", "version", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class CompanyDocumentSerializer(serializers.ModelSerializer):
    verified_by_email = serializers.EmailField(source="verified_by.email", read_only=True, default=None)

    class Meta:
        model = CompanyDocument
        fields = [
            "id", "doc_type", "title", "reference_no", "issue_date", "expiry_date",
            "attachment", "verified", "verified_by", "verified_by_email", "verified_at",
            "notes", "version", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "verified", "verified_by", "verified_by_email", "verified_at", "created_at", "updated_at"]

    def validate_attachment(self, value):
        if value is None:
            return value
        company = self.context.get("request").company
        if value.company_id != company.id:
            raise serializers.ValidationError("Attachment must belong to your company.")
        return value


# ---------------------------------------------------------------------------
# Section 02: Dynamic Roles, Permissions & Employee Profile Serializers
# ---------------------------------------------------------------------------

class PermissionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Permission
        fields = ["id", "code", "module", "action", "description"]


class RoleSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True, default=None)
    permission_codes = serializers.SlugRelatedField(
        source="permissions",
        many=True,
        slug_field="code",
        queryset=Permission.objects.all(),
        required=False,
    )
    employee_count = serializers.SerializerMethodField()

    class Meta:
        model = Role
        fields = [
            "id", "name", "code", "description", "department", "department_name",
            "permissions", "permission_codes", "approval_limit", "data_scope",
            "is_active", "is_system", "employee_count", "version",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "is_system", "employee_count", "created_at", "updated_at"]
        extra_kwargs = {"permissions": {"required": False}}

    def get_employee_count(self, obj):
        return obj.employees.count()

    def validate_department(self, value):
        if value is None:
            return value
        company = self.context.get("request").company
        if value.company_id != company.id:
            raise serializers.ValidationError("Department must belong to your company.")
        return value


class EmployeeProfileSerializer(serializers.ModelSerializer):
    user_id = serializers.UUIDField(source="membership.user.id", read_only=True)
    email = serializers.EmailField(source="membership.user.email", read_only=True)
    name = serializers.CharField(source="membership.user.name", required=False)
    is_active = serializers.BooleanField(source="membership.is_active", read_only=True)
    base_role = serializers.CharField(source="membership.role", read_only=True)
    branch_name = serializers.CharField(source="branch.name", read_only=True, default=None)
    department_name = serializers.CharField(source="department.name", read_only=True, default=None)
    supervisor_email = serializers.EmailField(source="supervisor.email", read_only=True, default=None)
    role_names = serializers.SerializerMethodField()
    effective_permissions = serializers.SerializerMethodField()
    account_status = serializers.SerializerMethodField()

    class Meta:
        model = EmployeeProfile
        fields = [
            "id", "user_id", "email", "name", "is_active", "base_role", "account_status",
            "employee_no", "phone", "alt_phone", "alt_email", "gender", "date_of_birth",
            "address", "city", "country", "employment_type", "probation_end_date",
            "branch", "branch_name",
            "department", "department_name", "job_title", "employment_status",
            "supervisor", "supervisor_email", "date_joined",
            "roles", "role_names", "warehouses", "effective_permissions",
            "version", "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "user_id", "email", "is_active", "base_role", "account_status",
            "role_names", "effective_permissions", "created_at", "updated_at",
        ]

    def get_account_status(self, obj):
        if obj.employment_status == EmployeeProfile.EmploymentStatus.SUSPENDED:
            return "locked"
        if not obj.membership.is_active or not obj.membership.user.is_active:
            return "deactivated"
        return "active"

    def get_role_names(self, obj):
        return [r.name for r in obj.roles.all() if r.is_active]

    def get_effective_permissions(self, obj):
        perms = set()
        for r in obj.roles.all():
            if r.is_active:
                for p in r.permissions.all():
                    perms.add(p.code)
        return sorted(perms)

    def validate_branch(self, value):
        if value is not None and value.company_id != self.context["request"].company.id:
            raise serializers.ValidationError("Branch must belong to your company.")
        return value

    def validate_department(self, value):
        if value is not None and value.company_id != self.context["request"].company.id:
            raise serializers.ValidationError("Department must belong to your company.")
        return value

    def validate_roles(self, value):
        company = self.context["request"].company
        for r in value:
            if r.company_id != company.id:
                raise serializers.ValidationError("All assigned roles must belong to your company.")
        return value

    def validate_warehouses(self, value):
        company = self.context["request"].company
        for w in value:
            if w.company_id != company.id:
                raise serializers.ValidationError("All warehouses must belong to your company.")
        return value

    def validate_supervisor(self, value):
        if value is None:
            return value
        company = self.context["request"].company
        m = getattr(value, "membership", None)
        if not m or m.company_id != company.id:
            raise serializers.ValidationError("Supervisor must belong to your company.")
        return value

    def update(self, instance, validated_data):
        membership_data = validated_data.pop("membership", None)
        if membership_data and "user" in membership_data and "name" in membership_data["user"]:
            instance.membership.user.name = membership_data["user"]["name"]
            instance.membership.user.save(update_fields=["name"])
        return super().update(instance, validated_data)


class EmployeeCreateSerializer(serializers.Serializer):
    email = serializers.EmailField()
    name = serializers.CharField(max_length=255)
    password = serializers.CharField(write_only=True)
    base_role = serializers.ChoiceField(choices=RoleChoices.choices, default=RoleChoices.VIEWER)
    employee_no = serializers.CharField(max_length=40, required=False, allow_blank=True, default="")
    phone = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")
    alt_phone = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")
    alt_email = serializers.EmailField(required=False, allow_blank=True, default="")
    gender = serializers.CharField(max_length=24, required=False, allow_blank=True, default="")
    date_of_birth = serializers.DateField(required=False, allow_null=True)
    address = serializers.CharField(required=False, allow_blank=True, default="")
    city = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")
    country = serializers.CharField(max_length=2, required=False, allow_blank=True, default="ET")
    employment_type = serializers.ChoiceField(
        choices=EmployeeProfile.EmploymentType.choices,
        default=EmployeeProfile.EmploymentType.FULL_TIME,
    )
    probation_end_date = serializers.DateField(required=False, allow_null=True)
    branch = serializers.UUIDField(required=False, allow_null=True)
    department = serializers.UUIDField(required=False, allow_null=True)
    job_title = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")
    supervisor = serializers.UUIDField(required=False, allow_null=True)
    date_joined = serializers.DateField(required=False, allow_null=True)
    roles = serializers.ListField(child=serializers.UUIDField(), required=False, default=list)
    warehouses = serializers.ListField(child=serializers.UUIDField(), required=False, default=list)

    def validate_password(self, value):
        validate_password(value)
        return value
