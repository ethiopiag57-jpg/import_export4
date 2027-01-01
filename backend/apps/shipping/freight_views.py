from decimal import Decimal
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.audit.services import log_action
from apps.core.exceptions import BusinessRuleError
from apps.core.models import round_money
from apps.core.permissions import ensure_company_context
from apps.core.viewsets import CompanySerializerMixin, CompanyViewSet
from apps.documents.services import next_number
from .models import FreightQuotation, FreightRFQ, Shipment, ShipmentCharge


class FreightRFQSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    shipment_number = serializers.CharField(source="shipment.number", read_only=True, default=None)
    quotation_count = serializers.SerializerMethodField()

    class Meta:
        model = FreightRFQ
        fields = [
            "id", "number", "shipment", "shipment_number", "mode",
            "origin", "destination", "cargo_weight_kg", "cargo_cbm",
            "package_count", "container_type", "required_equipment",
            "expected_ship_date", "required_arrival_date",
            "handling_notes", "special_instructions", "providers",
            "status", "quotation_count", "version", "created_at",
        ]
        read_only_fields = ["id", "number", "status", "quotation_count", "created_at"]

    def get_quotation_count(self, obj):
        return obj.quotations.count()

    def validate_shipment(self, value):
        return self.validate_same_company(value, "shipment")

    def validate_providers(self, value):
        for p in value:
            self.validate_same_company(p, "providers")
        return value

    def create(self, validated_data):
        providers = validated_data.pop("providers", [])
        rfq = FreightRFQ.objects.create(
            **validated_data,
            number=next_number(validated_data["company"], "FRFQ", timezone.now().year),
        )
        if providers:
            rfq.providers.set(providers)
        return rfq


class FreightQuotationSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    rfq_number = serializers.CharField(source="rfq.number", read_only=True)
    provider_name = serializers.CharField(source="provider.name", read_only=True)
    selected_by_email = serializers.EmailField(source="selected_by.email", read_only=True, default=None)

    class Meta:
        model = FreightQuotation
        fields = [
            "id", "rfq", "rfq_number", "provider", "provider_name",
            "base_freight", "handling_charges", "documentation_charges",
            "fuel_surcharge", "terminal_charges", "total_amount",
            "currency", "exchange_rate", "transit_days", "route",
            "etd", "eta", "free_days", "included_services", "excluded_services",
            "payment_terms", "valid_until", "selected", "selection_reason",
            "selected_by", "selected_by_email", "selected_at", "version", "created_at",
        ]
        read_only_fields = ["id", "total_amount", "selected", "selection_reason", "selected_by", "selected_by_email", "selected_at", "created_at"]

    def validate_rfq(self, value):
        return self.validate_same_company(value, "rfq")

    def validate_provider(self, value):
        return self.validate_same_company(value, "provider")

    def _calc_total(self, data, instance=None) -> Decimal:
        def get(k):
            return Decimal(str(data.get(k, getattr(instance, k, 0) if instance else 0) or 0))
        return round_money(
            get("base_freight")
            + get("handling_charges")
            + get("documentation_charges")
            + get("fuel_surcharge")
            + get("terminal_charges")
        )

    def create(self, validated_data):
        validated_data["total_amount"] = self._calc_total(validated_data)
        return super().create(validated_data)

    def update(self, instance, validated_data):
        validated_data["total_amount"] = self._calc_total(validated_data, instance)
        return super().update(instance, validated_data)


class FreightRFQViewSet(CompanyViewSet):
    queryset = FreightRFQ.objects.select_related("shipment").prefetch_related("providers", "quotations")
    serializer_class = FreightRFQSerializer
    required_feature = "logistics"
    allowed_roles = {"company_admin", "export_manager", "import_officer", "documentation_officer"}
    filterset_fields = ["status", "mode", "shipment"]
    search_fields = ["number", "origin", "destination"]

    @action(detail=True, methods=["post"])
    def issue(self, request, pk=None):
        rfq = self.get_object()
        rfq.status = FreightRFQ.Status.ISSUED
        rfq.save(update_fields=["status", "updated_at"])
        log_action(request.company, request.user, "freight_rfq.issued", "freight_rfq", rfq.id)
        return Response(FreightRFQSerializer(rfq).data)

    @action(detail=True, methods=["post"])
    def close(self, request, pk=None):
        rfq = self.get_object()
        rfq.status = FreightRFQ.Status.CLOSED
        rfq.save(update_fields=["status", "updated_at"])
        return Response(FreightRFQSerializer(rfq).data)


class FreightQuotationViewSet(CompanyViewSet):
    queryset = FreightQuotation.objects.select_related("rfq", "provider", "selected_by")
    serializer_class = FreightQuotationSerializer
    allowed_roles = {"company_admin", "export_manager", "import_officer", "documentation_officer"}
    filterset_fields = ["rfq", "provider", "selected", "currency"]

    @action(detail=False, methods=["get"])
    def compare(self, request):
        rfq_id = request.query_params.get("rfq")
        qs = self.get_queryset()
        if rfq_id:
            qs = qs.filter(rfq_id=rfq_id)
        quotes = list(qs)
        if not quotes:
            return Response([])
        min_total = min(q.total_amount for q in quotes)
        min_transit = min((q.transit_days for q in quotes if q.transit_days > 0), default=None)
        max_free = max(q.free_days for q in quotes)

        return Response([
            {
                "id": str(q.id),
                "rfq_number": q.rfq.number,
                "provider_name": q.provider.name,
                "base_freight": str(q.base_freight),
                "handling_charges": str(q.handling_charges),
                "total_amount": str(q.total_amount),
                "currency": q.currency,
                "transit_days": q.transit_days,
                "free_days": q.free_days,
                "is_lowest_cost": q.total_amount == min_total,
                "is_shortest_transit": min_transit is not None and q.transit_days == min_transit,
                "is_longest_free_time": q.free_days == max_free,
                "selected": q.selected,
                "selection_reason": q.selection_reason,
            }
            for q in sorted(quotes, key=lambda x: x.total_amount)
        ])

    @action(detail=True, methods=["post"])
    def select(self, request, pk=None):
        quote = self.get_object()
        reason = (request.data.get("reason") or request.data.get("selection_reason") or "").strip()
        if not reason:
            raise BusinessRuleError("A selection reason is required. The system never auto-selects a provider.")
        with transaction.atomic():
            FreightQuotation.objects.filter(company=request.company, rfq=quote.rfq).update(selected=False)
            quote.selected = True
            quote.selection_reason = reason
            quote.selected_by = request.user
            quote.selected_at = timezone.now()
            quote.save(update_fields=["selected", "selection_reason", "selected_by", "selected_at", "updated_at"])
            log_action(request.company, request.user, "freight_quote.selected", "freight_quotation", quote.id, after={"reason": reason, "total": str(quote.total_amount)})
        return Response(FreightQuotationSerializer(quote).data)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def shipment_cost_variance_view(request, pk):
    company, _ = ensure_company_context(request)
    if not company:
        return Response({"code": "company_inactive", "message": "No active company.", "fields": {}}, status=403)
    shp = Shipment.objects.filter(pk=pk, company=company).first()
    if not shp:
        return Response({"code": "not_found", "message": "Shipment not found.", "fields": {}}, status=404)
    agg = ShipmentCharge.objects.filter(company=company, shipment=shp).aggregate(
        est=Sum("estimated_amount"),
        quoted=Sum("quoted_amount"),
        budget=Sum("approved_budget"),
        actual=Sum("actual_amount"),
    )
    est = round_money(agg["est"] or 0)
    quoted = round_money(agg["quoted"] or 0)
    budget = round_money(agg["budget"] or 0)
    actual = round_money(agg["actual"] or 0)
    variance = round_money(actual - est)
    variance_pct = round_money((variance / est) * Decimal("100")) if est > 0 else Decimal("0.00")
    return Response({
        "shipment_id": str(shp.id),
        "shipment_number": shp.number,
        "estimated_cost": str(est),
        "quoted_cost": str(quoted),
        "approved_budget": str(budget),
        "actual_cost": str(actual),
        "variance": str(variance),
        "variance_pct": str(variance_pct),
    })
