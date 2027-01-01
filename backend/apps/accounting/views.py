from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.audit.services import log_action
from apps.core.exceptions import BusinessRuleError
from apps.core.models import round_money
from apps.core.permissions import FINANCE_ROLES, ROLE_COMPANY_ADMIN, has_role
from apps.core.viewsets import CompanySerializerMixin, CompanyViewSet
from apps.documents.services import next_number
from .models import Account, BankStatementLine, Budget, ExchangeRate, FiscalPeriod, JournalEntry, JournalLine, PostingRule, TaxCode
from .services import build_trial_balance, post_journal_entry, reverse_journal_entry, seed_default_coa


class AccountSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = Account
        fields = ["id", "code", "name", "account_type", "parent", "currency", "is_active", "version"]
        read_only_fields = ["id"]

    def validate_parent(self, value):
        return self.validate_same_company(value, "parent")


class AccountViewSet(CompanyViewSet):
    queryset = Account.objects.all()
    serializer_class = AccountSerializer
    allowed_roles = {"company_admin", "accounts_officer"}
    filterset_fields = ["account_type", "is_active"]
    search_fields = ["code", "name"]

    def destroy(self, request, *args, **kwargs):
        acct = self.get_object()
        if acct.journal_lines.exists():
            raise BusinessRuleError("Accounts used in journal entries cannot be deleted.")
        return super().destroy(request, *args, **kwargs)

    @action(detail=False, methods=["post"], url_path="seed-template")
    def seed_template(self, request):
        created = seed_default_coa(request.company, request.user)
        return Response({"created": created})


class FiscalPeriodSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = FiscalPeriod
        fields = ["id", "name", "start_date", "end_date", "status", "closed_at", "version"]
        read_only_fields = ["id", "status", "closed_at"]


class FiscalPeriodViewSet(CompanyViewSet):
    queryset = FiscalPeriod.objects.all()
    serializer_class = FiscalPeriodSerializer
    allowed_roles = {"company_admin", "accounts_officer"}

    @action(detail=True, methods=["post"], url_path="close")
    def close(self, request, pk=None):
        if not has_role(request.user, FINANCE_ROLES):
            return Response({"code": "permission_denied", "message": "Accounts or admin role required.", "fields": {}}, status=403)
        with transaction.atomic():
            period = FiscalPeriod.objects.select_for_update().get(pk=self.get_object().pk, company=request.company)
            if period.is_closed:
                raise BusinessRuleError("Period is already closed.")
            period.status = FiscalPeriod.Status.CLOSED
            period.closed_by = request.user
            period.closed_at = timezone.now()
            period.save(update_fields=["status", "closed_by", "closed_at"])
            log_action(request.company, request.user, "period.closed", "fiscal_period", period.id, after={"name": period.name})
        return Response(FiscalPeriodSerializer(period).data)

    @action(detail=True, methods=["post"], url_path="reopen")
    def reopen(self, request, pk=None):
        if not has_role(request.user, {ROLE_COMPANY_ADMIN}):
            return Response({"code": "permission_denied", "message": "Only company admins can reopen a closed period.", "fields": {}}, status=403)
        reason = (request.data.get("reason") or "").strip()
        if not reason:
            raise BusinessRuleError("A reason is required to reopen a closed period.")
        with transaction.atomic():
            period = FiscalPeriod.objects.select_for_update().get(pk=self.get_object().pk, company=request.company)
            period.status = FiscalPeriod.Status.OPEN
            period.save(update_fields=["status"])
            log_action(request.company, request.user, "period.reopened", "fiscal_period", period.id, after={"reason": reason})
        return Response(FiscalPeriodSerializer(period).data)


class JournalLineSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    account_code = serializers.CharField(source="account.code", read_only=True)
    account_name = serializers.CharField(source="account.name", read_only=True)

    class Meta:
        model = JournalLine
        fields = [
            "id", "account", "account_code", "account_name", "description",
            "currency", "exchange_rate", "debit_local", "credit_local",
            "partner", "shipment", "cost_center",
        ]
        read_only_fields = ["id", "account_code", "account_name"]

    def validate_account(self, value):
        return self.validate_same_company(value, "account")


class JournalEntrySerializer(CompanySerializerMixin, serializers.ModelSerializer):
    lines = JournalLineSerializer(many=True)
    period_name = serializers.CharField(source="period.name", read_only=True)
    total_debit = serializers.SerializerMethodField()
    total_credit = serializers.SerializerMethodField()

    class Meta:
        model = JournalEntry
        fields = [
            "id", "number", "entry_date", "period", "period_name", "status",
            "memo", "source_type", "source_id", "total_debit", "total_credit",
            "lines", "posted_at", "version", "created_at",
        ]
        read_only_fields = ["id", "number", "period_name", "status", "total_debit", "total_credit", "posted_at", "created_at"]

    def validate_period(self, value):
        return self.validate_same_company(value, "period")

    def get_total_debit(self, obj):
        return str(round_money(sum((l.debit_local for l in obj.lines.all()), Decimal("0.00"))))

    def get_total_credit(self, obj):
        return str(round_money(sum((l.credit_local for l in obj.lines.all()), Decimal("0.00"))))

    @transaction.atomic
    def create(self, validated_data):
        lines_data = validated_data.pop("lines", [])
        if not lines_data:
            raise serializers.ValidationError({"lines": ["Add at least one journal line."]})
        if validated_data["period"].is_closed:
            raise BusinessRuleError("Cannot create entries in a closed period.")
        entry = JournalEntry.objects.create(
            **validated_data,
            number=next_number(validated_data["company"], "JE", timezone.now().year),
        )
        for item in lines_data:
            JournalLine.objects.create(company=entry.company, created_by=self.context["request"].user, entry=entry, **item)
        return entry


class JournalEntryViewSet(CompanyViewSet):
    queryset = JournalEntry.objects.select_related("period").prefetch_related("lines__account")
    serializer_class = JournalEntrySerializer
    allowed_roles = {"company_admin", "accounts_officer"}
    filterset_fields = ["status", "period"]
    search_fields = ["number", "memo"]

    def update(self, request, *args, **kwargs):
        obj = self.get_object()
        if obj.status != JournalEntry.Status.DRAFT:
            raise BusinessRuleError("Posted journal entries cannot be edited. Use reversal.")
        return super().update(request, *args, **kwargs)

    @action(detail=True, methods=["post"], url_path="post")
    def post_entry(self, request, pk=None):
        if not has_role(request.user, FINANCE_ROLES):
            return Response({"code": "permission_denied", "message": "Accounts or admin role required.", "fields": {}}, status=403)
        entry = post_journal_entry(self.get_object().pk, request.company, request.user)
        return Response(JournalEntrySerializer(entry).data)

    @action(detail=True, methods=["post"], url_path="reverse")
    def reverse(self, request, pk=None):
        if not has_role(request.user, FINANCE_ROLES):
            return Response({"code": "permission_denied", "message": "Accounts or admin role required.", "fields": {}}, status=403)
        rev = reverse_journal_entry(self.get_object().pk, request.company, request.user, memo=request.data.get("memo", ""))
        return Response(JournalEntrySerializer(rev).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["get"], url_path="trial-balance")
    def trial_balance(self, request):
        return Response(build_trial_balance(request.company, request.query_params.get("period")))


class ExchangeRateSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = ExchangeRate
        fields = ["id", "currency", "rate_date", "rate_to_base", "source"]
        read_only_fields = ["id"]


class ExchangeRateViewSet(CompanyViewSet):
    queryset = ExchangeRate.objects.all()
    serializer_class = ExchangeRateSerializer
    allowed_roles = {"company_admin", "accounts_officer"}
    filterset_fields = ["currency"]


class BankStatementLineSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = BankStatementLine
        fields = ["id", "bank_account", "statement_date", "amount", "reference", "description", "matched_entry", "reconciled"]
        read_only_fields = ["id"]


class BankStatementLineViewSet(CompanyViewSet):
    queryset = BankStatementLine.objects.all()
    serializer_class = BankStatementLineSerializer
    allowed_roles = {"company_admin", "accounts_officer"}
    filterset_fields = ["reconciled"]


class TaxCodeSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = TaxCode
        fields = ["id", "code", "name", "rate_pct", "start_date", "end_date", "source_document"]
        read_only_fields = ["id"]


class TaxCodeViewSet(CompanyViewSet):
    queryset = TaxCode.objects.all()
    serializer_class = TaxCodeSerializer
    allowed_roles = {"company_admin", "accounts_officer"}


class BudgetSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    account_code = serializers.CharField(source="account.code", read_only=True)
    period_name = serializers.CharField(source="period.name", read_only=True)

    class Meta:
        model = Budget
        fields = ["id", "account", "account_code", "period", "period_name", "cost_center", "amount"]
        read_only_fields = ["id", "account_code", "period_name"]


class BudgetViewSet(CompanyViewSet):
    queryset = Budget.objects.select_related("account", "period")
    serializer_class = BudgetSerializer
    allowed_roles = {"company_admin", "accounts_officer"}
