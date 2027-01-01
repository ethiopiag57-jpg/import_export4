from datetime import timedelta
from decimal import Decimal
from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.audit.services import emit_event, log_action
from apps.core.exceptions import BusinessRuleError
from apps.core.models import round_money
from apps.core.permissions import FINANCE_ROLES, has_role
from apps.core.viewsets import CompanySerializerMixin, CompanyViewSet
from apps.documents.services import get_active_country_rules, next_number
from apps.shipping.models import CommercialInvoice
from .models import IncentiveClaim, LetterOfCredit, Payment, PaymentAllocation


class LetterOfCreditSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    partner_name = serializers.CharField(source="partner.name", read_only=True, default=None)
    days_to_expiry = serializers.SerializerMethodField()
    days_to_latest_ship = serializers.SerializerMethodField()

    class Meta:
        model = LetterOfCredit
        fields = [
            "id", "number", "direction", "partner", "partner_name", "bank", "proforma",
            "amount", "currency", "issue_date", "latest_ship_date", "expiry_date",
            "presentation_days", "margin_amount", "status", "terms",
            "days_to_expiry", "days_to_latest_ship", "version", "created_at",
        ]
        read_only_fields = ["id", "partner_name", "days_to_expiry", "days_to_latest_ship", "created_at"]

    def validate_partner(self, value):
        return self.validate_same_company(value, "partner")

    def validate_bank(self, value):
        return self.validate_same_company(value, "bank")

    def validate_proforma(self, value):
        return self.validate_same_company(value, "proforma")

    def get_days_to_expiry(self, obj):
        return (obj.expiry_date - timezone.now().date()).days if obj.expiry_date else None

    def get_days_to_latest_ship(self, obj):
        return (obj.latest_ship_date - timezone.now().date()).days if obj.latest_ship_date else None


class LetterOfCreditViewSet(CompanyViewSet):
    queryset = LetterOfCredit.objects.select_related("partner", "bank", "proforma")
    serializer_class = LetterOfCreditSerializer
    allowed_roles = {"company_admin", "accounts_officer", "import_officer", "export_manager"}
    filterset_fields = ["direction", "status", "currency"]
    search_fields = ["number", "partner__name"]

    @action(detail=False, methods=["get"], url_path="alerts")
    def alerts(self, request):
        today = timezone.now().date()
        cutoff = today + timedelta(days=30)
        lcs = self.get_queryset().filter(status__in=["open", "amended"]).filter(expiry_date__lte=cutoff)
        out = []
        for lc in lcs:
            out.append({
                "id": str(lc.id),
                "number": lc.number,
                "expiry_date": lc.expiry_date,
                "latest_ship_date": lc.latest_ship_date,
                "days_to_expiry": (lc.expiry_date - today).days,
                "days_to_ship": (lc.latest_ship_date - today).days if lc.latest_ship_date else None,
            })
        return Response(out)


class PaymentAllocationSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    invoice_number = serializers.CharField(source="invoice.number", read_only=True)

    class Meta:
        model = PaymentAllocation
        fields = ["id", "invoice", "invoice_number", "amount", "realised_fx_diff"]
        read_only_fields = ["id", "invoice_number", "realised_fx_diff"]

    def validate_invoice(self, value):
        return self.validate_same_company(value, "invoice")


class PaymentSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    allocations = PaymentAllocationSerializer(many=True, required=False)
    partner_name = serializers.CharField(source="partner.name", read_only=True)
    created_by_email = serializers.EmailField(source="created_by.email", read_only=True, default=None)

    class Meta:
        model = Payment
        fields = [
            "id", "number", "direction", "partner", "partner_name", "method", "reference",
            "amount", "bank_charges", "currency", "exchange_rate", "payment_date",
            "status", "export_type", "fx_surrendered_amount", "fx_retained_amount",
            "realised_fx_gain_loss", "allocations", "created_by_email", "notes", "version", "created_at",
        ]
        read_only_fields = [
            "id", "number", "partner_name", "status", "fx_surrendered_amount",
            "fx_retained_amount", "realised_fx_gain_loss", "created_by_email", "created_at",
        ]

    def validate_partner(self, value):
        return self.validate_same_company(value, "partner")

    @transaction.atomic
    def create(self, validated_data):
        allocs_data = validated_data.pop("allocations", [])
        payment = Payment.objects.create(
            **validated_data,
            number=next_number(validated_data["company"], "PAY", timezone.now().year),
        )
        # Apply dated FX surrender/retention rule if configured for the company's country
        if payment.direction == Payment.Direction.INBOUND:
            fx_rule = get_active_country_rules(
                payment.company, payment.company.country, "fx_surrender", payment.payment_date
            ).filter(code__iexact=payment.export_type).first()
            if fx_rule and fx_rule.rate is not None:
                surrender_pct = Decimal(str(fx_rule.rate))
                payment.fx_surrendered_amount = round_money(payment.amount * surrender_pct / Decimal("100"))
                payment.fx_retained_amount = round_money(payment.amount - payment.fx_surrendered_amount)
            else:
                payment.fx_retained_amount = payment.amount

        total_fx_diff = Decimal("0.00")
        alloc_total = Decimal("0.00")
        for a in allocs_data:
            inv = a["invoice"]
            amt = a["amount"]
            alloc_total += amt
            if alloc_total > payment.amount:
                raise BusinessRuleError("Total allocated amount cannot exceed the payment amount.")
            # Realised FX gain/loss = local received - local booked (PDF Section 32.1)
            fx_diff = round_money(amt * (payment.exchange_rate - inv.exchange_rate))
            total_fx_diff += fx_diff
            PaymentAllocation.objects.create(
                company=payment.company,
                created_by=self.context["request"].user,
                payment=payment,
                invoice=inv,
                amount=amt,
                realised_fx_diff=fx_diff,
            )
        payment.realised_fx_gain_loss = round_money(total_fx_diff)
        payment.save(update_fields=["fx_surrendered_amount", "fx_retained_amount", "realised_fx_gain_loss"])
        return payment


class PaymentViewSet(CompanyViewSet):
    queryset = Payment.objects.select_related("partner", "created_by").prefetch_related("allocations__invoice")
    serializer_class = PaymentSerializer
    allowed_roles = {"company_admin", "accounts_officer"}
    filterset_fields = ["direction", "status", "currency", "partner"]
    search_fields = ["number", "reference", "partner__name"]

    @action(detail=True, methods=["post"], url_path="approve")
    def approve(self, request, pk=None):
        if not has_role(request.user, FINANCE_ROLES):
            return Response({"code": "permission_denied", "message": "Accounts officer or admin required.", "fields": {}}, status=403)
        payment = self.get_object()
        if payment.status == Payment.Status.APPROVED:
            raise BusinessRuleError("Payment is already approved.")
        # Maker-checker control (PDF Section 35)
        if payment.created_by_id == request.user.id:
            return Response(
                {"code": "permission_denied", "message": "The person who created a payment cannot approve it.", "fields": {}},
                status=403,
            )
        payment.status = Payment.Status.APPROVED
        payment.approved_by = request.user
        payment.approved_at = timezone.now()
        payment.save(update_fields=["status", "approved_by", "approved_at"])
        log_action(request.company, request.user, "payment.approved", "payment", payment.id, after={"amount": str(payment.amount)})
        emit_event(request.company, "payment.approved", f"payment.approved:{payment.id}", {"payment_id": str(payment.id)})
        return Response(PaymentSerializer(payment).data)

    @action(detail=False, methods=["get"], url_path="ageing")
    def ageing(self, request):
        today = timezone.now().date()
        buckets = {"current": Decimal("0"), "days_1_30": Decimal("0"), "days_31_60": Decimal("0"), "days_61_90": Decimal("0"), "days_90_plus": Decimal("0")}
        rows = []
        invoices = CommercialInvoice.objects.filter(company=request.company, status="issued").select_related("buyer").annotate(
            paid_sum=Sum("allocations__amount", filter=Q(allocations__payment__status=Payment.Status.APPROVED))
        )
        for inv in invoices:
            paid = inv.paid_sum or Decimal("0")
            bal = round_money(inv.grand_total - paid)
            if bal <= 0:
                continue
            ref_date = inv.due_date or inv.invoice_date
            overdue = (today - ref_date).days
            if overdue <= 0:
                buckets["current"] += bal
                bucket = "current"
            elif overdue <= 30:
                buckets["days_1_30"] += bal
                bucket = "1-30"
            elif overdue <= 60:
                buckets["days_31_60"] += bal
                bucket = "31-60"
            elif overdue <= 90:
                buckets["days_61_90"] += bal
                bucket = "61-90"
            else:
                buckets["days_90_plus"] += bal
                bucket = "90+"
            rows.append({
                "invoice_id": str(inv.id),
                "number": inv.number,
                "buyer": inv.buyer_name_snapshot,
                "currency": inv.currency,
                "total": str(inv.grand_total),
                "paid": str(paid),
                "balance": str(bal),
                "due_date": str(ref_date),
                "days_overdue": max(overdue, 0),
                "bucket": bucket,
            })
        return Response({"summary": {k: str(round_money(v)) for k, v in buckets.items()}, "invoices": rows})


class IncentiveClaimSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    invoice_number = serializers.CharField(source="invoice.number", read_only=True)

    class Meta:
        model = IncentiveClaim
        fields = [
            "id", "invoice", "invoice_number", "sector", "rate_pct",
            "eligible_amount", "claimed_amount", "received_amount",
            "claim_date", "received_date", "status", "source_rule_ref", "version", "created_at",
        ]
        read_only_fields = ["id", "invoice_number", "eligible_amount", "created_at"]

    def validate_invoice(self, value):
        return self.validate_same_company(value, "invoice")

    def create(self, validated_data):
        inv = validated_data["invoice"]
        eligible = round_money(inv.grand_total * validated_data["rate_pct"] / Decimal("100"))
        validated_data["eligible_amount"] = eligible
        if not validated_data.get("claimed_amount"):
            validated_data["claimed_amount"] = eligible
        return super().create(validated_data)


class IncentiveClaimViewSet(CompanyViewSet):
    queryset = IncentiveClaim.objects.select_related("invoice")
    serializer_class = IncentiveClaimSerializer
    allowed_roles = {"company_admin", "accounts_officer"}
    filterset_fields = ["status", "sector"]
