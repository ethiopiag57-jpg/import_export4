from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .models import Company, Invitation, Membership, RoleChoices, User


class CompanySerializer(serializers.ModelSerializer):
    class Meta:
        model = Company
        fields = [
            "id", "name", "address", "country", "email", "phone", "base_currency",
            "bin", "erc_no", "erc_date", "irc_no", "irc_date",
            "tin", "trade_licence_no", "trade_licence_expiry", "nbe_account_no",
            "signature_name", "po_approval_limit", "misc_cost_approval_limit",
            "version", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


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
    membership_active = serializers.SerializerMethodField()
    two_factor_enabled = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id", "email", "name", "is_active", "role",
            "company_id", "company_name", "membership_active", "two_factor_enabled",
            "created_at",
        ]
        read_only_fields = ["id", "email", "created_at", "company_id", "company_name", "two_factor_enabled"]

    def get_role(self, obj):
        m = getattr(obj, "membership", None)
        return m.role if m else None

    def get_company_id(self, obj):
        m = getattr(obj, "membership", None)
        return str(m.company_id) if m else None

    def get_company_name(self, obj):
        m = getattr(obj, "membership", None)
        return m.company.name if m else None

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
