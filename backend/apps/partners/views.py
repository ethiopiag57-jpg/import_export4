from datetime import timedelta
from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.audit.services import log_action
from apps.core.crypto import decrypt_value, encrypt_value, mask_account_number
from apps.core.permissions import BANK_UNMASK_ROLES, has_role
from apps.core.viewsets import CompanySerializerMixin, CompanyViewSet
from .models import BankAccount, Partner, PartnerAddress, PartnerCommunication, PartnerContact, PartnerDispute, ScreeningResult


class PartnerAddressSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = PartnerAddress
        fields = ["id", "partner", "kind", "address_text", "city", "country", "is_primary", "version"]
        read_only_fields = ["id"]

    def validate_partner(self, value):
        return self.validate_same_company(value, "partner")


class PartnerContactSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = PartnerContact
        fields = ["id", "partner", "person", "title", "phone", "email", "is_primary", "version"]
        read_only_fields = ["id"]

    def validate_partner(self, value):
        return self.validate_same_company(value, "partner")


class BankAccountSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    account_no = serializers.CharField(write_only=True, required=False, allow_blank=False)
    account_no_display = serializers.SerializerMethodField()

    class Meta:
        model = BankAccount
        fields = [
            "id", "partner", "bank_name", "branch", "account_no",
            "account_no_display", "swift_code", "currency", "is_default", "version",
        ]
        read_only_fields = ["id", "account_no_display"]

    def validate_partner(self, value):
        return self.validate_same_company(value, "partner")

    def validate_swift_code(self, value):
        return value.strip().upper() if value else ""

    def get_account_no_display(self, obj):
        request = self.context.get("request")
        raw = decrypt_value(obj.account_no_encrypted)
        if request and has_role(request.user, BANK_UNMASK_ROLES):
            return raw or f"****{obj.account_no_last4}"
        return mask_account_number(raw or f"0000{obj.account_no_last4}")

    def create(self, validated_data):
        raw_no = validated_data.pop("account_no", "")
        if not raw_no:
            raise serializers.ValidationError({"account_no": ["Account number is required."]})
        validated_data["account_no_encrypted"] = encrypt_value(raw_no.strip())
        validated_data["account_no_last4"] = raw_no.strip()[-4:]
        return super().create(validated_data)

    def update(self, instance, validated_data):
        raw_no = validated_data.pop("account_no", None)
        if raw_no:
            validated_data["account_no_encrypted"] = encrypt_value(raw_no.strip())
            validated_data["account_no_last4"] = raw_no.strip()[-4:]
        return super().update(instance, validated_data)


class ScreeningResultSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    reviewed_by_email = serializers.EmailField(source="reviewed_by.email", read_only=True, default=None)

    class Meta:
        model = ScreeningResult
        fields = [
            "id", "partner", "match_score", "decision", "reason",
            "list_name", "list_date", "reviewed_by_email", "reviewed_at", "created_at",
        ]
        read_only_fields = ["id", "reviewed_by_email", "reviewed_at", "created_at"]

    def validate_partner(self, value):
        return self.validate_same_company(value, "partner")


class PartnerSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    addresses = PartnerAddressSerializer(many=True, read_only=True)
    contacts = PartnerContactSerializer(many=True, read_only=True)
    bank_accounts = BankAccountSerializer(many=True, read_only=True)
    duplicate_warning = serializers.SerializerMethodField()

    class Meta:
        model = Partner
        fields = [
            "id", "partner_type", "name", "country", "tax_id", "email", "phone",
            "registration_no", "preferred_currency", "payment_terms", "delivery_terms", "credit_limit",
            "verification_status", "verified_at",
            "bin_vat", "erc_no", "erc_date", "irc_no", "irc_date",
            "cnf_registration_no", "port", "licence_expiry", "notes", "is_active",
            "addresses", "contacts", "bank_accounts", "duplicate_warning",
            "version", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "verification_status", "verified_at", "duplicate_warning", "created_at", "updated_at"]

    def get_duplicate_warning(self, obj):
        request = self.context.get("request")
        if not request or not getattr(request, "company", None):
            return False
        q = Q(name__iexact=obj.name)
        if obj.email:
            q |= Q(email__iexact=obj.email)
        if obj.tax_id:
            q |= Q(tax_id__iexact=obj.tax_id)
        return Partner.objects.filter(company=request.company).exclude(pk=obj.pk).filter(q).exists()


class PartnerViewSet(CompanyViewSet):
    queryset = Partner.objects.prefetch_related("addresses", "contacts", "bank_accounts")
    serializer_class = PartnerSerializer
    allowed_roles = {
        "company_admin", "export_manager", "merchandiser",
        "import_officer", "documentation_officer", "accounts_officer",
    }
    filterset_fields = ["partner_type", "country", "is_active"]
    search_fields = ["name", "email", "tax_id", "cnf_registration_no", "country"]
    ordering_fields = ["name", "created_at", "licence_expiry"]

    @action(detail=True, methods=["get", "post"], url_path="banks")
    def banks(self, request, pk=None):
        partner = self.get_object()
        if request.method == "GET":
            qs = BankAccount.objects.filter(company=request.company, partner=partner)
            return Response(BankAccountSerializer(qs, many=True, context={"request": request}).data)
        data = {**request.data, "partner": str(partner.id)}
        serializer = BankAccountSerializer(data=data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        bank = serializer.save(company=request.company, created_by=request.user, partner=partner)
        log_action(request.company, request.user, "partner.bank_added", "partner", partner.id, after={"bank": bank.bank_name})
        return Response(BankAccountSerializer(bank, context={"request": request}).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get", "post"], url_path="contacts")
    def contacts(self, request, pk=None):
        partner = self.get_object()
        if request.method == "GET":
            qs = PartnerContact.objects.filter(company=request.company, partner=partner)
            return Response(PartnerContactSerializer(qs, many=True, context={"request": request}).data)
        data = {**request.data, "partner": str(partner.id)}
        serializer = PartnerContactSerializer(data=data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        contact = serializer.save(company=request.company, created_by=request.user, partner=partner)
        return Response(PartnerContactSerializer(contact).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get", "post"], url_path="addresses")
    def addresses(self, request, pk=None):
        partner = self.get_object()
        if request.method == "GET":
            qs = PartnerAddress.objects.filter(company=request.company, partner=partner)
            return Response(PartnerAddressSerializer(qs, many=True, context={"request": request}).data)
        data = {**request.data, "partner": str(partner.id)}
        serializer = PartnerAddressSerializer(data=data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        addr = serializer.save(company=request.company, created_by=request.user, partner=partner)
        return Response(PartnerAddressSerializer(addr).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get", "post"], url_path="screen")
    def screen(self, request, pk=None):
        partner = self.get_object()
        if request.method == "GET":
            qs = ScreeningResult.objects.filter(company=request.company, partner=partner)
            return Response(ScreeningResultSerializer(qs, many=True).data)
        data = {
            "partner": str(partner.id),
            "match_score": request.data.get("match_score", "0.00"),
            "decision": request.data.get("decision", "clear"),
            "reason": request.data.get("reason", "Manual compliance screening completed."),
            "list_name": request.data.get("list_name", "Internal Sanctions List"),
            "list_date": request.data.get("list_date", str(timezone.now().date())),
        }
        serializer = ScreeningResultSerializer(data=data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        res = serializer.save(
            company=request.company,
            created_by=request.user,
            partner=partner,
            reviewed_by=request.user,
            reviewed_at=timezone.now(),
        )
        log_action(request.company, request.user, "partner.screened", "partner", partner.id, after={"decision": res.decision})
        return Response(ScreeningResultSerializer(res).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["get"], url_path="licence-alerts")
    def licence_alerts(self, request):
        today = timezone.now().date()
        cutoff = today + timedelta(days=60)
        partners = self.get_queryset().filter(
            licence_expiry__isnull=False,
            licence_expiry__lte=cutoff,
        ).order_by("licence_expiry")
        alerts = []
        for p in partners:
            days_left = (p.licence_expiry - today).days
            severity = "expired" if days_left < 0 else ("urgent" if days_left <= 7 else ("warning" if days_left <= 30 else "info"))
            alerts.append({
                "partner_id": str(p.id),
                "name": p.name,
                "partner_type": p.partner_type,
                "licence_expiry": p.licence_expiry,
                "days_left": days_left,
                "severity": severity,
            })
        return Response(alerts)

    @action(detail=True, methods=["post"], url_path="verify")
    def verify(self, request, pk=None):
        partner = self.get_object()
        decision = request.data.get("status", "verified")
        if decision not in ("verified", "rejected"):
            return Response({"code": "validation_error", "message": "status must be 'verified' or 'rejected'.", "fields": {}}, status=400)
        partner.verification_status = decision
        partner.verified_by = request.user
        partner.verified_at = timezone.now()
        partner.save(update_fields=["verification_status", "verified_by", "verified_at", "updated_at"])
        log_action(request.company, request.user, f"partner.{decision}", "partner", partner.id)
        return Response(PartnerSerializer(partner, context={"request": request}).data)

    @action(detail=True, methods=["get", "post"], url_path="disputes")
    def disputes(self, request, pk=None):
        partner = self.get_object()
        if request.method == "GET":
            qs = PartnerDispute.objects.filter(company=request.company, partner=partner)
            return Response(PartnerDisputeSerializer(qs, many=True).data)
        data = {**request.data, "partner": str(partner.id)}
        ser = PartnerDisputeSerializer(data=data, context={"request": request})
        ser.is_valid(raise_exception=True)
        obj = ser.save(company=request.company, created_by=request.user, partner=partner)
        log_action(request.company, request.user, "partner.dispute_created", "partner", partner.id, after={"subject": obj.subject})
        return Response(PartnerDisputeSerializer(obj).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get", "post"], url_path="communications")
    def communications(self, request, pk=None):
        partner = self.get_object()
        if request.method == "GET":
            qs = PartnerCommunication.objects.filter(company=request.company, partner=partner)
            return Response(PartnerCommunicationSerializer(qs, many=True).data)
        data = {**request.data, "partner": str(partner.id), "communicated_at": request.data.get("communicated_at") or timezone.now().isoformat()}
        ser = PartnerCommunicationSerializer(data=data, context={"request": request})
        ser.is_valid(raise_exception=True)
        obj = ser.save(company=request.company, created_by=request.user, partner=partner)
        return Response(PartnerCommunicationSerializer(obj).data, status=status.HTTP_201_CREATED)


class PartnerDisputeSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = PartnerDispute
        fields = ["id", "partner", "subject", "description", "severity", "status", "resolution_notes", "resolved_at", "created_at"]
        read_only_fields = ["id", "resolved_at", "created_at"]

    def validate_partner(self, value):
        return self.validate_same_company(value, "partner")


class PartnerCommunicationSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = PartnerCommunication
        fields = ["id", "partner", "channel", "subject", "summary", "communicated_at", "created_at"]
        read_only_fields = ["id", "created_at"]

    def validate_partner(self, value):
        return self.validate_same_company(value, "partner")


class BankAccountViewSet(CompanyViewSet):
    queryset = BankAccount.objects.select_related("partner")
    serializer_class = BankAccountSerializer
    allowed_roles = {"company_admin", "accounts_officer", "export_manager"}
    filterset_fields = ["partner", "currency"]
