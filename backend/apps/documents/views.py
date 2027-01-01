from pathlib import Path
from django.conf import settings
from django.http import FileResponse
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.audit.services import log_action
from apps.core.permissions import IsCompanyAdmin, RolePermission
from apps.core.viewsets import CompanyViewSet
from .models import Attachment, CountryRule, Sequence
from .services import store_private_file


class SequenceSerializer(serializers.ModelSerializer):
    preview = serializers.SerializerMethodField()

    class Meta:
        model = Sequence
        fields = ["id", "doc_type", "prefix", "year", "last_number", "padding", "preview"]
        read_only_fields = ["id", "last_number", "preview"]

    def get_preview(self, obj):
        return str(obj)


class SequenceViewSet(viewsets.ModelViewSet):
    serializer_class = SequenceSerializer
    permission_classes = [IsAuthenticated, IsCompanyAdmin]
    filterset_fields = ["doc_type", "year"]

    def get_queryset(self):
        company = getattr(self.request, "company", None)
        if not company:
            return Sequence.objects.none()
        return Sequence.objects.filter(company=company)

    def perform_create(self, serializer):
        serializer.save(company=self.request.company)


class AttachmentSerializer(serializers.ModelSerializer):
    uploaded_by_email = serializers.EmailField(source="uploaded_by.email", read_only=True)

    class Meta:
        model = Attachment
        fields = [
            "id", "object_type", "object_id", "original_name",
            "mime_type", "size_bytes", "uploaded_by_email", "created_at",
        ]
        read_only_fields = ["id", "original_name", "mime_type", "size_bytes", "uploaded_by_email", "created_at"]


class AttachmentViewSet(CompanyViewSet):
    queryset = Attachment.objects.select_related("uploaded_by")
    serializer_class = AttachmentSerializer
    parser_classes = [MultiPartParser, FormParser]
    filterset_fields = ["object_type", "object_id"]
    http_method_names = ["get", "post", "delete"]

    def create(self, request, *args, **kwargs):
        uploaded = request.FILES.get("file")
        if not uploaded:
            return Response(
                {"code": "validation_error", "message": "File is required.", "fields": {"file": ["Required."]}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        object_type = request.data.get("object_type", "general")
        object_id = request.data.get("object_id", "")
        if not object_id:
            return Response(
                {"code": "validation_error", "message": "object_id is required.", "fields": {"object_id": ["Required."]}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        key, mime, size = store_private_file(uploaded, subdir=f"attachments/{request.company.id}")
        att = Attachment.objects.create(
            company=request.company,
            created_by=request.user,
            uploaded_by=request.user,
            object_type=object_type,
            object_id=str(object_id),
            original_name=uploaded.name[:255],
            file_key=key,
            mime_type=mime,
            size_bytes=size,
        )
        log_action(request.company, request.user, "attachment.uploaded", object_type, object_id, after={"file": att.original_name})
        return Response(AttachmentSerializer(att).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"], url_path="download")
    def download(self, request, pk=None):
        att = self.get_object()
        root = Path(settings.PRIVATE_MEDIA_ROOT).resolve()
        path = (root / att.file_key).resolve()
        if not str(path).startswith(str(root)) or not path.is_file():
            return Response({"code": "not_found", "message": "File not found on storage.", "fields": {}}, status=404)
        response = FileResponse(open(path, "rb"), content_type=att.mime_type)
        response["Content-Disposition"] = f'attachment; filename="{att.original_name}"'
        response["X-Content-Type-Options"] = "nosniff"
        return response


class CountryRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = CountryRule
        fields = [
            "id", "country_code", "rule_type", "code", "name", "rate",
            "parameters", "start_date", "end_date", "source_document",
            "verified_by", "is_active", "version", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class CountryRuleViewSet(CompanyViewSet):
    queryset = CountryRule.objects.all()
    serializer_class = CountryRuleSerializer
    allowed_roles = {"company_admin", "accounts_officer", "export_manager"}
    filterset_fields = ["country_code", "rule_type", "is_active"]
    search_fields = ["code", "name", "source_document"]
