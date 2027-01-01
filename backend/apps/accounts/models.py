import uuid
from decimal import Decimal
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models

from apps.core.permissions import (
    ROLE_ACCOUNTS_OFFICER,
    ROLE_COMPANY_ADMIN,
    ROLE_DOCUMENTATION_OFFICER,
    ROLE_EXPORT_MANAGER,
    ROLE_IMPORT_OFFICER,
    ROLE_MERCHANDISER,
    ROLE_TENDER_OFFICER,
    ROLE_VIEWER,
)


class RoleChoices(models.TextChoices):
    COMPANY_ADMIN = ROLE_COMPANY_ADMIN, "Company Admin"
    EXPORT_MANAGER = ROLE_EXPORT_MANAGER, "Export Manager"
    MERCHANDISER = ROLE_MERCHANDISER, "Merchandiser"
    IMPORT_OFFICER = ROLE_IMPORT_OFFICER, "Import Officer"
    DOCUMENTATION_OFFICER = ROLE_DOCUMENTATION_OFFICER, "Documentation Officer"
    ACCOUNTS_OFFICER = ROLE_ACCOUNTS_OFFICER, "Accounts Officer"
    TENDER_OFFICER = ROLE_TENDER_OFFICER, "Tender Officer"
    VIEWER = ROLE_VIEWER, "Viewer / Auditor"


class Company(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending Approval"
        ACTIVE = "active", "Active"
        SUSPENDED = "suspended", "Suspended"
        REJECTED = "rejected", "Rejected"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    registration_no = models.CharField(max_length=100, blank=True, db_index=True)
    business_type = models.CharField(max_length=80, blank=True, default="import_export")
    address = models.TextField(blank=True)
    country = models.CharField(max_length=2, default="ET")
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=64, blank=True)
    base_currency = models.CharField(max_length=3, default="ETB")
    supported_currencies = models.JSONField(default=list, blank=True)
    fiscal_year_start_month = models.PositiveSmallIntegerField(default=1)
    # Lifecycle status
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    suspended_reason = models.TextField(blank=True)
    suspended_at = models.DateTimeField(null=True, blank=True)
    # Bangladesh & general trade licences
    bin = models.CharField(max_length=100, blank=True)
    erc_no = models.CharField(max_length=100, blank=True)
    erc_date = models.DateField(null=True, blank=True)
    irc_no = models.CharField(max_length=100, blank=True)
    irc_date = models.DateField(null=True, blank=True)
    # Ethiopia trade licences & NBE
    tin = models.CharField(max_length=100, blank=True)
    trade_licence_no = models.CharField(max_length=100, blank=True)
    trade_licence_expiry = models.DateField(null=True, blank=True)
    nbe_account_no = models.CharField(max_length=100, blank=True)
    # Document branding
    logo_file_key = models.CharField(max_length=255, blank=True)
    signature_name = models.CharField(max_length=255, blank=True)
    # Approval limits
    po_approval_limit = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("50000.00"))
    misc_cost_approval_limit = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("500.00"))
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    version = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Email is required.")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True, db_index=True)
    name = models.CharField(max_length=255)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["name"]

    def __str__(self):
        return self.email


class Membership(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="membership")
    company = models.ForeignKey(Company, on_delete=models.PROTECT, related_name="memberships", db_index=True)
    role = models.CharField(max_length=40, choices=RoleChoices.choices, default=RoleChoices.VIEWER)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.email} @ {self.company.name} ({self.role})"


class Invitation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.ForeignKey(Company, on_delete=models.PROTECT, related_name="invitations")
    email = models.EmailField(db_index=True)
    role = models.CharField(max_length=40, choices=RoleChoices.choices)
    token_hash = models.CharField(max_length=64, unique=True, db_index=True)
    invited_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="sent_invitations")
    expires_at = models.DateTimeField()
    accepted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class PasswordResetToken(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reset_tokens")
    token_hash = models.CharField(max_length=64, unique=True, db_index=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class TwoFactorDevice(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="two_factor")
    secret_encrypted = models.TextField()
    is_enabled = models.BooleanField(default=False)
    recovery_codes_hashed = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class SubscriptionPlan(models.Model):
    """Configurable SaaS subscription plans (limits & feature flags, no hardcoded prices)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=40, unique=True, db_index=True)
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    max_employees = models.PositiveIntegerField(null=True, blank=True, help_text="Null means unlimited")
    max_branches = models.PositiveIntegerField(null=True, blank=True, help_text="Null means unlimited")
    max_storage_mb = models.PositiveIntegerField(null=True, blank=True, help_text="Null means unlimited")
    features = models.JSONField(
        default=dict,
        blank=True,
        help_text="Feature flags e.g. import, export, logistics, reporting, integrations",
    )
    monthly_price = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    annual_price = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    trial_days = models.PositiveIntegerField(default=14)
    billing_interval = models.CharField(max_length=20, choices=[("monthly", "Monthly"), ("annual", "Annual")], default="monthly")
    max_monthly_transactions = models.PositiveIntegerField(null=True, blank=True)
    api_rate_limit = models.PositiveIntegerField(null=True, blank=True)
    currency = models.CharField(max_length=3, default="USD")
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "name"]

    def __str__(self):
        return f"{self.name} ({self.code})"


class CompanySubscription(models.Model):
    class Status(models.TextChoices):
        TRIAL = "trial", "Trial"
        ACTIVE = "active", "Active"
        PAST_DUE = "past_due", "Past Due"
        CANCELLED = "cancelled", "Cancelled"
        EXPIRED = "expired", "Expired"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.OneToOneField(Company, on_delete=models.PROTECT, related_name="subscription")
    plan = models.ForeignKey(SubscriptionPlan, on_delete=models.PROTECT, related_name="subscriptions")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    starts_at = models.DateField()
    ends_at = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.company.name} — {self.plan.name} ({self.status})"


class CompanyRegistration(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending Review"
        INFO_REQUESTED = "info_requested", "Info Requested"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company_name = models.CharField(max_length=255, db_index=True)
    registration_no = models.CharField(max_length=100, blank=True)
    business_type = models.CharField(max_length=80, blank=True, default="import_export")
    tin = models.CharField(max_length=100, blank=True)
    trade_licence_no = models.CharField(max_length=100, blank=True)
    country = models.CharField(max_length=2, default="ET")
    base_currency = models.CharField(max_length=3, default="ETB")
    address = models.TextField(blank=True)
    company_email = models.EmailField()
    company_phone = models.CharField(max_length=64, blank=True)
    admin_name = models.CharField(max_length=255)
    admin_email = models.EmailField(db_index=True)
    requested_plan = models.ForeignKey(
        SubscriptionPlan, on_delete=models.SET_NULL, null=True, blank=True, related_name="registrations"
    )
    documents = models.JSONField(default=list, blank=True, help_text="List of {name, reference, url_or_key}")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)
    review_reason = models.TextField(blank=True)
    history = models.JSONField(default=list, blank=True)
    reviewed_by = models.ForeignKey(
        User, on_delete=models.PROTECT, null=True, blank=True, related_name="reviewed_registrations"
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    approved_company = models.ForeignKey(
        Company, on_delete=models.PROTECT, null=True, blank=True, related_name="source_registrations"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.company_name} ({self.status})"


class CompanyBranch(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.ForeignKey(Company, on_delete=models.PROTECT, related_name="branches", db_index=True)
    name = models.CharField(max_length=255)
    code = models.CharField(max_length=32)
    address = models.TextField(blank=True)
    phone = models.CharField(max_length=64, blank=True)
    email = models.EmailField(blank=True)
    manager = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="managed_branches")
    warehouses = models.ManyToManyField("inventory.Warehouse", blank=True, related_name="branches")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, null=True, blank=True, related_name="created_branches")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    version = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["code", "name"]
        constraints = [
            models.UniqueConstraint(fields=["company", "code"], name="uniq_branch_company_code"),
        ]

    def __str__(self):
        return f"{self.code} - {self.name}"


class Department(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.ForeignKey(Company, on_delete=models.PROTECT, related_name="departments", db_index=True)
    branch = models.ForeignKey(CompanyBranch, on_delete=models.SET_NULL, null=True, blank=True, related_name="departments")
    name = models.CharField(max_length=120)
    code = models.CharField(max_length=32)
    description = models.TextField(blank=True)
    manager = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="managed_departments")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, null=True, blank=True, related_name="created_departments")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    version = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["code", "name"]
        constraints = [
            models.UniqueConstraint(fields=["company", "code"], name="uniq_department_company_code"),
        ]

    def __str__(self):
        return f"{self.code} - {self.name}"


class CompanySetting(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.OneToOneField(Company, on_delete=models.CASCADE, related_name="settings")
    financial_settings = models.JSONField(default=dict, blank=True)
    document_numbering = models.JSONField(default=dict, blank=True)
    approval_policies = models.JSONField(default=dict, blank=True)
    extra = models.JSONField(default=dict, blank=True)
    updated_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="updated_company_settings")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    version = models.PositiveIntegerField(default=1)

    def __str__(self):
        return f"Settings for {self.company.name}"


class CompanyDocument(models.Model):
    class DocType(models.TextChoices):
        REGISTRATION = "registration", "Business Registration"
        TIN = "tin", "TIN Certificate"
        LICENCE = "licence", "Trade Licence"
        TAX_CLEARANCE = "tax_clearance", "Tax Clearance"
        OTHER = "other", "Other"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.ForeignKey(Company, on_delete=models.PROTECT, related_name="documents", db_index=True)
    doc_type = models.CharField(max_length=40, choices=DocType.choices, default=DocType.OTHER)
    title = models.CharField(max_length=255)
    reference_no = models.CharField(max_length=120, blank=True)
    issue_date = models.DateField(null=True, blank=True)
    expiry_date = models.DateField(null=True, blank=True)
    attachment = models.ForeignKey("documents.Attachment", on_delete=models.SET_NULL, null=True, blank=True, related_name="company_documents")
    verified = models.BooleanField(default=False)
    verified_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="verified_company_documents")
    verified_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, null=True, blank=True, related_name="uploaded_company_documents")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    version = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.title} ({self.company.name})"


# ---------------------------------------------------------------------------
# Section 02: Dynamic Roles, Granular Permissions & Employee Profiles
# ---------------------------------------------------------------------------

class Permission(models.Model):
    """Module/action permission catalog (e.g. import.approve, payment.create)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=80, unique=True, db_index=True)
    module = models.CharField(max_length=40, db_index=True)
    action = models.CharField(max_length=40)
    description = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["module", "action"]

    def __str__(self):
        return self.code


class Role(models.Model):
    """Company-defined dynamic role with permissions, approval limit & data scope."""

    class DataScope(models.TextChoices):
        COMPANY = "company", "Company-wide"
        BRANCH = "branch", "Branch-level"
        DEPARTMENT = "department", "Department-level"
        WAREHOUSE = "warehouse", "Warehouse-level"
        ASSIGNED = "assigned", "Assigned Records Only"
        OWN = "own", "Created By User Only"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.ForeignKey(Company, on_delete=models.PROTECT, related_name="custom_roles", db_index=True)
    name = models.CharField(max_length=120)
    code = models.CharField(max_length=60)
    description = models.TextField(blank=True)
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True, related_name="roles")
    permissions = models.ManyToManyField(Permission, blank=True, related_name="roles")
    approval_limit = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Null means unlimited approval authority",
    )
    data_scope = models.CharField(max_length=20, choices=DataScope.choices, default=DataScope.OWN)
    is_active = models.BooleanField(default=True)
    is_system = models.BooleanField(default=False)
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, null=True, blank=True, related_name="created_roles")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    version = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["company", "code"], name="uniq_role_company_code"),
        ]

    def __str__(self):
        return f"{self.name} ({self.company.name})"


class EmployeeProfile(models.Model):
    """Extended employee record attached to a user's company membership."""

    class EmploymentStatus(models.TextChoices):
        ACTIVE = "active", "Active"
        ON_LEAVE = "on_leave", "On Leave"
        SUSPENDED = "suspended", "Suspended"
        TERMINATED = "terminated", "Terminated"

    class EmploymentType(models.TextChoices):
        FULL_TIME = "full_time", "Full-Time"
        PART_TIME = "part_time", "Part-Time"
        CONTRACT = "contract", "Contract"
        TEMPORARY = "temporary", "Temporary"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.ForeignKey(Company, on_delete=models.PROTECT, related_name="employees", db_index=True)
    membership = models.OneToOneField(Membership, on_delete=models.CASCADE, related_name="employee_profile")
    employee_no = models.CharField(max_length=40, blank=True, db_index=True)
    phone = models.CharField(max_length=64, blank=True)
    alt_phone = models.CharField(max_length=64, blank=True)
    alt_email = models.EmailField(blank=True)
    gender = models.CharField(max_length=24, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    address = models.TextField(blank=True)
    city = models.CharField(max_length=120, blank=True)
    country = models.CharField(max_length=2, blank=True, default="ET")
    employment_type = models.CharField(
        max_length=20,
        choices=EmploymentType.choices,
        default=EmploymentType.FULL_TIME,
    )
    probation_end_date = models.DateField(null=True, blank=True)
    branch = models.ForeignKey(CompanyBranch, on_delete=models.SET_NULL, null=True, blank=True, related_name="employees")
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True, related_name="employees")
    job_title = models.CharField(max_length=120, blank=True)
    employment_status = models.CharField(
        max_length=20,
        choices=EmploymentStatus.choices,
        default=EmploymentStatus.ACTIVE,
        db_index=True,
    )
    supervisor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="direct_reports")
    date_joined = models.DateField(null=True, blank=True)
    roles = models.ManyToManyField(Role, blank=True, related_name="employees")
    warehouses = models.ManyToManyField("inventory.Warehouse", blank=True, related_name="assigned_employees")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    version = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["membership__user__name", "membership__user__email"]
        constraints = [
            models.UniqueConstraint(
                fields=["company", "employee_no"],
                condition=~models.Q(employee_no=""),
                name="uniq_employee_no_per_company",
            ),
        ]

    def __str__(self):
        return f"{self.membership.user.email} ({self.employee_no or 'no-id'})"


# ---------------------------------------------------------------------------
# Super Admin Panel: Platform Modules, Global Settings & Support Tickets
# ---------------------------------------------------------------------------

class PlatformModule(models.Model):
    """Platform-wide module registry & emergency enable/disable switch."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=40, unique=True, db_index=True)
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=40, default="box")
    is_enabled = models.BooleanField(default=True)
    dependencies = models.JSONField(default=list, blank=True)
    config = models.JSONField(default=dict, blank=True)
    sort_order = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "name"]

    def __str__(self):
        return f"{self.name} ({self.code})"


class PlatformSetting(models.Model):
    """Global SaaS platform configuration (no raw secrets stored here)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    platform_name = models.CharField(max_length=120, default="T Docs 2.0")
    default_language = models.CharField(max_length=10, default="en")
    supported_languages = models.JSONField(default=list, blank=True)
    default_timezone = models.CharField(max_length=64, default="UTC")
    supported_currencies = models.JSONField(default=list, blank=True)
    maintenance_mode = models.BooleanField(default=False)
    maintenance_message = models.CharField(max_length=255, blank=True)
    password_min_length = models.PositiveSmallIntegerField(default=10)
    login_max_attempts = models.PositiveSmallIntegerField(default=5)
    session_timeout_seconds = models.PositiveIntegerField(default=28800)
    smtp_host = models.CharField(max_length=255, blank=True)
    sms_provider = models.CharField(max_length=80, blank=True)
    storage_backend = models.CharField(max_length=40, default="local_private")
    updated_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="updated_platform_settings")
    updated_at = models.DateTimeField(auto_now=True)
    version = models.PositiveIntegerField(default=1)


class SupportTicket(models.Model):
    class Priority(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"
        URGENT = "urgent", "Urgent"

    class Status(models.TextChoices):
        NEW = "new", "New"
        OPEN = "open", "Open"
        IN_PROGRESS = "in_progress", "In Progress"
        WAITING_COMPANY = "waiting_company", "Waiting for Company"
        RESOLVED = "resolved", "Resolved"
        CLOSED = "closed", "Closed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    number = models.CharField(max_length=32, unique=True, db_index=True)
    company = models.ForeignKey(Company, on_delete=models.PROTECT, related_name="support_tickets", db_index=True)
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="submitted_tickets")
    assigned_to = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="assigned_tickets")
    subject = models.CharField(max_length=255)
    description = models.TextField()
    priority = models.CharField(max_length=20, choices=Priority.choices, default=Priority.MEDIUM)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.NEW, db_index=True)
    messages = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
