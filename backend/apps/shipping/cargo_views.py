from rest_framework import serializers, status
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import ensure_company_context
from apps.core.viewsets import CompanySerializerMixin, CompanyViewSet
from .cargo_engine import (
    allocate_cargo_cost,
    calculate_cbm_and_weights,
    estimate_containers,
    seed_default_containers,
)
from .models import CargoPackage, ContainerSpec


class ContainerSpecSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = ContainerSpec
        fields = [
            "id", "code", "name",
            "internal_length_cm", "internal_width_cm", "internal_height_cm",
            "door_width_cm", "door_height_cm",
            "max_payload_kg", "tare_weight_kg", "max_gross_weight_kg",
            "nominal_cbm", "usable_cbm", "carrier", "equipment_spec",
            "is_active", "version", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class CargoPackageSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    shipment_number = serializers.CharField(source="shipment.number", read_only=True, default=None)
    product_sku = serializers.CharField(source="product.sku", read_only=True, default=None)

    class Meta:
        model = CargoPackage
        fields = [
            "id", "shipment", "shipment_number", "product", "product_sku",
            "package_code", "package_type", "description", "quantity",
            "length", "width", "height", "dimension_unit",
            "net_weight", "gross_weight", "weight_unit",
            "stackable", "rotatable", "fragile", "special_handling", "hazardous_class",
            "calculated_cbm", "total_net_kg", "total_gross_kg",
            "version", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "calculated_cbm", "total_net_kg", "total_gross_kg", "created_at", "updated_at"]

    def validate_shipment(self, value):
        return self.validate_same_company(value, "shipment")

    def validate_product(self, value):
        return self.validate_same_company(value, "product")

    def _compute(self, validated_data, instance=None):
        def get(k, default=None):
            return validated_data.get(k, getattr(instance, k, default) if instance else default)

        calc = calculate_cbm_and_weights(
            length=get("length", 0),
            width=get("width", 0),
            height=get("height", 0),
            dimension_unit=get("dimension_unit", "cm"),
            quantity=get("quantity", 1),
            net_weight=get("net_weight", 0),
            gross_weight=get("gross_weight", 0),
            weight_unit=get("weight_unit", "kg"),
        )
        validated_data["calculated_cbm"] = calc["total_cbm"]
        validated_data["total_net_kg"] = calc["total_net_kg"]
        validated_data["total_gross_kg"] = calc["total_gross_kg"]
        return validated_data

    def create(self, validated_data):
        return super().create(self._compute(validated_data))

    def update(self, instance, validated_data):
        return super().update(instance, self._compute(validated_data, instance))


class ContainerSpecViewSet(CompanyViewSet):
    queryset = ContainerSpec.objects.all()
    serializer_class = ContainerSpecSerializer
    allowed_roles = {"company_admin", "export_manager", "import_officer", "documentation_officer"}
    filterset_fields = ["is_active", "carrier"]
    search_fields = ["code", "name", "carrier"]

    @action(detail=False, methods=["post"], url_path="seed-defaults")
    def seed_defaults(self, request):
        created = seed_default_containers(request.company, request.user)
        return Response({"created": created, "total": ContainerSpec.objects.filter(company=request.company).count()})


class CargoPackageViewSet(CompanyViewSet):
    queryset = CargoPackage.objects.select_related("shipment", "product")
    serializer_class = CargoPackageSerializer
    allowed_roles = {"company_admin", "export_manager", "import_officer", "documentation_officer", "merchandiser"}
    filterset_fields = ["shipment", "product", "package_type", "stackable", "fragile"]
    search_fields = ["package_code", "description"]


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def cargo_calculate_cbm_view(request):
    d = request.data
    res = calculate_cbm_and_weights(
        length=d.get("length", 0),
        width=d.get("width", 0),
        height=d.get("height", 0),
        dimension_unit=d.get("dimension_unit", "cm"),
        quantity=d.get("quantity", 1),
        net_weight=d.get("net_weight", 0),
        gross_weight=d.get("gross_weight", 0),
        weight_unit=d.get("weight_unit", "kg"),
    )
    return Response({k: str(v) for k, v in res.items()})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def cargo_estimate_containers_view(request):
    company, _ = ensure_company_context(request)
    if not company:
        return Response({"code": "company_inactive", "message": "No active company.", "fields": {}}, status=403)
    d = request.data
    spec_id = d.get("container_spec")
    if spec_id:
        obj = ContainerSpec.objects.filter(pk=spec_id, company=company).first()
        if not obj:
            raise BusinessRuleError("Container specification not found in your company.")
        spec = {
            "usable_cbm": obj.usable_cbm,
            "max_payload_kg": obj.max_payload_kg,
            "door_width_cm": obj.door_width_cm,
            "door_height_cm": obj.door_height_cm,
            "internal_length_cm": obj.internal_length_cm,
            "internal_width_cm": obj.internal_width_cm,
            "internal_height_cm": obj.internal_height_cm,
        }
    else:
        spec = {
            "usable_cbm": d.get("usable_cbm", "60"),
            "max_payload_kg": d.get("max_payload_kg", "25000"),
            "door_width_cm": d.get("door_width_cm", "234"),
            "door_height_cm": d.get("door_height_cm", "258.5"),
            "internal_length_cm": d.get("internal_length_cm", "1203.2"),
            "internal_width_cm": d.get("internal_width_cm", "235.2"),
            "internal_height_cm": d.get("internal_height_cm", "269.8"),
        }
    res = estimate_containers(
        total_cbm=d.get("total_cbm", 0),
        total_gross_kg=d.get("total_gross_kg", 0),
        spec=spec,
        packages=d.get("packages", []),
    )
    return Response(res)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def cargo_allocate_cost_view(request):
    d = request.data
    method = d.get("method", "cbm")
    if method not in {"cbm", "weight", "quantity", "value", "equal"}:
        raise BusinessRuleError("Invalid allocation method. Use cbm, weight, quantity, value, or equal.")
    res = allocate_cargo_cost(
        total_cost=d.get("total_cost", 0),
        items=d.get("items", []),
        method=method,
    )
    return Response(res)
