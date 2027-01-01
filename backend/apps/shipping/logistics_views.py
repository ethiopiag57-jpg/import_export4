import math
from decimal import Decimal
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.core.models import round_money
from apps.core.viewsets import CompanySerializerMixin, CompanyViewSet
from .models import ShipmentLeg, Vehicle, WagonSpec


def _d(val, default="0") -> Decimal:
    return Decimal(str(val if val not in (None, "") else default))


class WagonSpecSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = WagonSpec
        fields = [
            "id", "code", "name", "operator", "payload_kg", "usable_cbm",
            "internal_length_cm", "internal_width_cm", "internal_height_cm",
            "cargo_restrictions", "is_available", "version", "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class VehicleSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = Vehicle
        fields = [
            "id", "registration_no", "vehicle_type", "driver_name", "driver_phone",
            "payload_kg", "capacity_cbm", "dimensions",
            "insurance_expiry", "inspection_expiry", "is_available", "current_location",
            "version", "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class ShipmentLegSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    shipment_number = serializers.CharField(source="shipment.number", read_only=True)

    class Meta:
        model = ShipmentLeg
        fields = [
            "id", "shipment", "shipment_number", "sequence", "mode", "provider",
            "origin", "destination", "booking_reference", "reference_no",
            "scheduled_departure", "scheduled_arrival", "actual_departure", "actual_arrival",
            "cost", "currency", "status", "milestones", "notes", "version", "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def validate_shipment(self, value):
        return self.validate_same_company(value, "shipment")


class WagonSpecViewSet(CompanyViewSet):
    queryset = WagonSpec.objects.all()
    serializer_class = WagonSpecSerializer
    allowed_roles = {"company_admin", "export_manager", "import_officer", "documentation_officer"}
    filterset_fields = ["operator", "is_available"]
    search_fields = ["code", "name", "operator"]


class VehicleViewSet(CompanyViewSet):
    queryset = Vehicle.objects.all()
    serializer_class = VehicleSerializer
    allowed_roles = {"company_admin", "export_manager", "import_officer", "documentation_officer"}
    filterset_fields = ["vehicle_type", "is_available"]
    search_fields = ["registration_no", "driver_name", "current_location"]


class ShipmentLegViewSet(CompanyViewSet):
    queryset = ShipmentLeg.objects.select_related("shipment")
    serializer_class = ShipmentLegSerializer
    allowed_roles = {"company_admin", "export_manager", "import_officer", "documentation_officer"}
    filterset_fields = ["shipment", "mode", "status"]

    @action(detail=True, methods=["post"], url_path="add-milestone")
    def add_milestone(self, request, pk=None):
        leg = self.get_object()
        event = (request.data.get("event") or "").strip()
        location = (request.data.get("location") or "").strip()
        note = (request.data.get("note") or "").strip()
        milestones = list(leg.milestones or [])
        milestones.append({
            "event": event,
            "location": location,
            "note": note,
            "actor": request.user.email,
            "at": timezone.now().isoformat(),
        })
        leg.milestones = milestones
        new_status = request.data.get("status")
        if new_status and new_status in {c[0] for c in ShipmentLeg.Status.choices}:
            leg.status = new_status
        leg.save(update_fields=["milestones", "status", "updated_at"])
        return Response(ShipmentLegSerializer(leg).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def air_chargeable_weight_view(request):
    """VW = (L * W * H * Q) / D; CW = max(gross_weight, VW)."""
    d = request.data
    l_cm = _d(d.get("length_cm"))
    w_cm = _d(d.get("width_cm"))
    h_cm = _d(d.get("height_cm"))
    qty = _d(d.get("quantity"), "1")
    divisor = _d(d.get("divisor"), "6000")
    gross_kg = _d(d.get("gross_weight_kg"))
    rate_per_kg = _d(d.get("rate_per_kg"))
    surcharges = _d(d.get("surcharges"))

    vw = (l_cm * w_cm * h_cm * qty / divisor).quantize(Decimal("0.01")) if divisor > 0 else Decimal("0.00")
    cw = max(gross_kg, vw).quantize(Decimal("0.01"))
    est_cost = round_money(cw * rate_per_kg + surcharges)
    return Response({
        "volumetric_weight_kg": str(vw),
        "gross_weight_kg": str(gross_kg.quantize(Decimal("0.01"))),
        "chargeable_weight_kg": str(cw),
        "divisor": str(divisor),
        "estimated_freight": str(est_cost),
    })


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def rail_wagon_estimate_view(request):
    """W = max(ceil(weight / wagon_payload), ceil(cbm / wagon_usable_cbm))."""
    d = request.data
    weight_kg = _d(d.get("cargo_weight_kg"))
    cbm = _d(d.get("cargo_cbm"))
    payload_kg = _d(d.get("wagon_payload_kg"), "50000")
    usable_cbm = _d(d.get("wagon_usable_cbm"), "65")

    w_by_wt = int(math.ceil(weight_kg / payload_kg)) if (weight_kg > 0 and payload_kg > 0) else 0
    w_by_vol = int(math.ceil(cbm / usable_cbm)) if (cbm > 0 and usable_cbm > 0) else 0
    wagons = max(w_by_wt, w_by_vol)
    return Response({
        "wagons_by_weight": w_by_wt,
        "wagons_by_volume": w_by_vol,
        "estimated_wagons": wagons,
        "note": "Preliminary planning estimate only; follow rail operator allocation rules.",
    })


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def road_cost_view(request):
    """Road Cost = (distance * rate_per_km) + other_charges."""
    d = request.data
    distance_km = _d(d.get("distance_km"))
    rate_per_km = _d(d.get("rate_per_km"))
    other_charges = _d(d.get("other_charges"))
    base = round_money(distance_km * rate_per_km)
    total = round_money(base + other_charges)
    return Response({
        "distance_km": str(distance_km),
        "base_cost": str(base),
        "other_charges": str(round_money(other_charges)),
        "total_road_cost": str(total),
    })
