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
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    address = models.TextField(blank=True)
    country = models.CharField(max_length=2, default="ET")
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=64, blank=True)
    base_currency = models.CharField(max_length=3, default="ETB")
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
