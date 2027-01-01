from django.db import transaction
from rest_framework import serializers, viewsets
from rest_framework.permissions import IsAuthenticated

from .exceptions import ConflictError
from .permissions import RolePermission, ensure_company_context


class CompanySerializerMixin:
    """Validate that referenced company-scoped relations belong to the caller's company."""

    def get_company(self):
        request = self.context.get("request")
        if request is not None and getattr(request, "company", None) is not None:
            return request.company
        if self.instance is not None and hasattr(self.instance, "company"):
            return self.instance.company
        return None

    def validate_same_company(self, obj, field_name: str):
        if obj is None:
            return obj
        company = self.get_company()
        if company is not None and hasattr(obj, "company_id") and obj.company_id != company.id:
            raise serializers.ValidationError({field_name: ["Referenced record does not belong to your company."]})
        return obj

    def check_version(self, instance, attrs):
        if instance is None:
            return
        incoming_version = attrs.get("version")
        if incoming_version is not None and incoming_version != instance.version:
            raise ConflictError(
                "This record was updated by another user. Please refresh and try again."
            )


class CompanyViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated, RolePermission]

    def get_queryset(self):
        qs = super().get_queryset()
        company, _ = ensure_company_context(self.request)
        if company is None:
            return qs.none()
        return qs.filter(company=company)

    def perform_create(self, serializer):
        serializer.save(company=self.request.company, created_by=self.request.user)

    @transaction.atomic
    def perform_update(self, serializer):
        instance = self.get_object()
        # Lock row during update for safe optimistic concurrency check
        model = instance.__class__
        locked = model.objects.select_for_update().get(pk=instance.pk, company=self.request.company)
        incoming = self.request.data.get("version")
        if incoming is not None:
            try:
                incoming_int = int(incoming)
            except (TypeError, ValueError):
                raise ConflictError("Invalid version value.")
            if incoming_int != locked.version:
                raise ConflictError("This record was updated by another user. Refresh and try again.")
        serializer.instance = locked
        serializer.save(version=locked.version + 1)
