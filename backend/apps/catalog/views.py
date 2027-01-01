import csv
import io
from decimal import Decimal, InvalidOperation
from pathlib import Path
from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.http import FileResponse
from django.utils import timezone
import openpyxl
from rest_framework import serializers, status
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from apps.audit.services import log_action
from apps.core.models import round_money
from apps.core.viewsets import CompanySerializerMixin, CompanyViewSet
from apps.documents.services import delete_private_file, store_private_file
from .models import Catalogue, CatalogueItem, CatalogueSendLog, HSCode, Product


class ProductSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    total_cost = serializers.SerializerMethodField()
    margin_amount = serializers.SerializerMethodField()
    margin_pct = serializers.SerializerMethodField()
    reorder_point = serializers.SerializerMethodField()
    has_photo = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = [
            "id", "sku", "name", "description", "category", "hs_code", "hs_code_bd",
            "country_of_origin", "package_dimensions", "moq", "certificates_notes",
            "unit", "net_wt", "gross_wt", "cbm", "cost", "packing_cost", "selling_price",
            "currency", "incentive_pct", "avg_daily_use", "lead_time_days", "safety_stock",
            "has_photo", "total_cost", "margin_amount", "margin_pct", "reorder_point",
            "is_active", "version", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "has_photo", "total_cost", "margin_amount", "margin_pct", "reorder_point", "created_at", "updated_at"]

    def get_has_photo(self, obj):
        return bool(obj.photo_key)

    def get_total_cost(self, obj):
        return str(round_money(obj.cost + obj.packing_cost))

    def get_margin_amount(self, obj):
        return str(round_money(obj.selling_price - (obj.cost + obj.packing_cost)))

    def get_margin_pct(self, obj):
        if obj.selling_price and obj.selling_price > 0:
            margin = (obj.selling_price - (obj.cost + obj.packing_cost)) / obj.selling_price * Decimal("100")
            return str(round_money(margin))
        return "0.00"

    def get_reorder_point(self, obj):
        rp = obj.avg_daily_use * Decimal(obj.lead_time_days) + obj.safety_stock
        return str(round_money(rp))


def _parse_import_rows(uploaded_file):
    name = (uploaded_file.name or "").lower()
    rows = []
    if name.endswith(".xlsx"):
        wb = openpyxl.load_workbook(uploaded_file, read_only=True, data_only=True)
        ws = wb.active
        it = ws.iter_rows(values_only=True)
        headers = [str(h or "").strip().lower() for h in next(it, [])]
        for idx, raw in enumerate(it, start=2):
            if not any(raw):
                continue
            row = {headers[i]: (raw[i] if i < len(raw) else None) for i in range(len(headers)) if headers[i]}
            row["_row"] = idx
            rows.append(row)
    elif name.endswith(".csv"):
        text = uploaded_file.read().decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))
        for idx, raw in enumerate(reader, start=2):
            row = {str(k).strip().lower(): v for k, v in raw.items() if k}
            row["_row"] = idx
            rows.append(row)
    else:
        raise serializers.ValidationError({"file": ["Only .csv or .xlsx files are supported."]})
    return rows


def _to_dec(value, default="0"):
    if value is None or str(value).strip() == "":
        return Decimal(default)
    try:
        d = Decimal(str(value).strip())
        if d < 0:
            raise ValueError("negative")
        return d
    except (InvalidOperation, ValueError):
        raise ValueError(f"Invalid non-negative decimal: {value}")


def _validate_product_rows(rows):
    valid = []
    errors = []
    seen_skus = set()
    for row in rows:
        row_no = row.get("_row", 0)
        sku = str(row.get("sku") or "").strip()
        name = str(row.get("name") or "").strip()
        row_errors = []
        if not sku:
            row_errors.append("sku is required")
        elif sku.lower() in seen_skus:
            row_errors.append(f"duplicate sku '{sku}' in file")
        else:
            seen_skus.add(sku.lower())
        if not name:
            row_errors.append("name is required")
        parsed = {"sku": sku, "name": name}
        for field in ("net_wt", "gross_wt", "cbm", "cost", "packing_cost", "selling_price", "incentive_pct"):
            try:
                parsed[field] = _to_dec(row.get(field), "0")
            except ValueError as exc:
                row_errors.append(f"{field}: {exc}")
        parsed["hs_code"] = str(row.get("hs_code") or "").strip()
        parsed["hs_code_bd"] = str(row.get("hs_code_bd") or "").strip()
        parsed["unit"] = str(row.get("unit") or "PCS").strip() or "PCS"
        parsed["currency"] = (str(row.get("currency") or "USD").strip() or "USD").upper()[:3]
        parsed["category"] = str(row.get("category") or "").strip()
        if row_errors:
            errors.append({"row": row_no, "sku": sku, "errors": row_errors})
        else:
            valid.append(parsed)
    return valid, errors


class ProductViewSet(CompanyViewSet):
    queryset = Product.objects.all()
    serializer_class = ProductSerializer
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    allowed_roles = {"company_admin", "export_manager", "merchandiser", "import_officer"}
    filterset_fields = ["category", "currency", "is_active", "hs_code"]
    search_fields = ["sku", "name", "hs_code", "hs_code_bd", "category"]
    ordering_fields = ["sku", "name", "selling_price", "created_at"]

    def perform_create(self, serializer):
        photo = self.request.FILES.get("photo")
        photo_key = ""
        if photo:
            photo_key, _mime, _size = store_private_file(photo, subdir=f"products/{self.request.company.id}", image_only=True)
        product = serializer.save(company=self.request.company, created_by=self.request.user, photo_key=photo_key)
        log_action(self.request.company, self.request.user, "product.created", "product", product.id, after={"sku": product.sku})

    @transaction.atomic
    def perform_update(self, serializer):
        from apps.core.exceptions import ConflictError

        instance = self.get_object()
        locked = Product.objects.select_for_update().get(pk=instance.pk, company=self.request.company)
        incoming = self.request.data.get("version")
        if incoming is not None:
            try:
                incoming_int = int(incoming)
            except (TypeError, ValueError):
                raise ConflictError("Invalid version value.")
            if incoming_int != locked.version:
                raise ConflictError("This record was updated by another user. Refresh and try again.")
        serializer.instance = locked
        old_key = locked.photo_key
        photo = self.request.FILES.get("photo")
        if photo:
            new_key, _mime, _size = store_private_file(photo, subdir=f"products/{self.request.company.id}", image_only=True)
            serializer.save(photo_key=new_key, version=locked.version + 1)
            if old_key and old_key != new_key:
                delete_private_file(old_key)
        else:
            # Photo is optional on edit — preserve existing photo_key
            serializer.save(version=locked.version + 1)

    @action(detail=True, methods=["get"], url_path="photo")
    def photo(self, request, pk=None):
        product = self.get_object()
        if not product.photo_key:
            return Response({"code": "not_found", "message": "No photo uploaded.", "fields": {}}, status=404)
        root = Path(settings.PRIVATE_MEDIA_ROOT).resolve()
        path = (root / product.photo_key).resolve()
        if not str(path).startswith(str(root)) or not path.is_file():
            return Response({"code": "not_found", "message": "Photo file missing.", "fields": {}}, status=404)
        return FileResponse(open(path, "rb"))

    @action(detail=False, methods=["post"], url_path="import/preview", parser_classes=[MultiPartParser, FormParser])
    def import_preview(self, request):
        uploaded = request.FILES.get("file")
        if not uploaded:
            return Response({"code": "validation_error", "message": "File is required.", "fields": {"file": ["Required."]}}, status=400)
        rows = _parse_import_rows(uploaded)
        valid, errors = _validate_product_rows(rows)
        preview = [{k: str(v) if isinstance(v, Decimal) else v for k, v in r.items()} for r in valid[:50]]
        return Response({"total_rows": len(rows), "valid_count": len(valid), "error_count": len(errors), "preview": preview, "errors": errors})

    @action(detail=False, methods=["post"], url_path="import", parser_classes=[MultiPartParser, FormParser])
    def import_commit(self, request):
        uploaded = request.FILES.get("file")
        if not uploaded:
            return Response({"code": "validation_error", "message": "File is required.", "fields": {"file": ["Required."]}}, status=400)
        rows = _parse_import_rows(uploaded)
        valid, errors = _validate_product_rows(rows)
        if errors:
            return Response(
                {"code": "validation_error", "message": "Import aborted: fix row errors first (no partial import).", "fields": {"errors": errors}},
                status=400,
            )
        created = 0
        updated = 0
        with transaction.atomic():
            for item in valid:
                sku = item.pop("sku")
                _, was_created = Product.objects.update_or_create(
                    company=request.company,
                    sku=sku,
                    defaults={**item, "created_by": request.user},
                )
                if was_created:
                    created += 1
                else:
                    updated += 1
        log_action(request.company, request.user, "product.imported", "product", "bulk", after={"created": created, "updated": updated})
        return Response({"created": created, "updated": updated, "total": created + updated})


class CatalogueItemSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = CatalogueItem
        fields = [
            "id", "product", "sku_snapshot", "name_snapshot", "hs_code_snapshot",
            "unit_snapshot", "moq", "price", "currency",
        ]
        read_only_fields = ["id", "sku_snapshot", "name_snapshot", "hs_code_snapshot", "unit_snapshot"]

    def validate_product(self, value):
        return self.validate_same_company(value, "product")


class CatalogueSendLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = CatalogueSendLog
        fields = ["id", "recipients", "subject", "status", "error", "sent_at", "created_at"]


class CatalogueSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    items = CatalogueItemSerializer(many=True, required=False)
    send_logs = CatalogueSendLogSerializer(many=True, read_only=True)
    partner_name = serializers.CharField(source="partner.name", read_only=True, default=None)

    class Meta:
        model = Catalogue
        fields = ["id", "partner", "partner_name", "title", "currency", "notes", "valid_until", "items", "send_logs", "version", "created_at", "updated_at"]
        read_only_fields = ["id", "send_logs", "partner_name", "created_at", "updated_at"]

    def validate_partner(self, value):
        return self.validate_same_company(value, "partner")

    @transaction.atomic
    def create(self, validated_data):
        items_data = validated_data.pop("items", [])
        catalogue = Catalogue.objects.create(**validated_data)
        for item in items_data:
            p = item["product"]
            CatalogueItem.objects.create(
                company=catalogue.company,
                created_by=catalogue.created_by,
                catalogue=catalogue,
                product=p,
                sku_snapshot=p.sku,
                name_snapshot=p.name,
                hs_code_snapshot=p.hs_code,
                unit_snapshot=p.unit,
                moq=item.get("moq", Decimal("1")),
                price=item["price"],
                currency=item.get("currency", catalogue.currency),
            )
        return catalogue

    @transaction.atomic
    def update(self, instance, validated_data):
        items_data = validated_data.pop("items", None)
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        instance.save()
        if items_data is not None:
            instance.items.all().delete()
            for item in items_data:
                p = item["product"]
                CatalogueItem.objects.create(
                    company=instance.company,
                    created_by=self.context["request"].user,
                    catalogue=instance,
                    product=p,
                    sku_snapshot=p.sku,
                    name_snapshot=p.name,
                    hs_code_snapshot=p.hs_code,
                    unit_snapshot=p.unit,
                    moq=item.get("moq", Decimal("1")),
                    price=item["price"],
                    currency=item.get("currency", instance.currency),
                )
        return instance


class CatalogueViewSet(CompanyViewSet):
    queryset = Catalogue.objects.select_related("partner").prefetch_related("items", "send_logs")
    serializer_class = CatalogueSerializer
    allowed_roles = {"company_admin", "export_manager", "merchandiser"}
    filterset_fields = ["partner", "currency"]
    search_fields = ["title"]

    @action(detail=True, methods=["post"], url_path="send")
    def send_catalogue(self, request, pk=None):
        catalogue = self.get_object()
        recipients = request.data.get("recipients") or []
        if isinstance(recipients, str):
            recipients = [r.strip() for r in recipients.split(",") if r.strip()]
        if not recipients:
            return Response(
                {"code": "validation_error", "message": "Choose at least one recipient email.", "fields": {"recipients": ["Required."]}},
                status=400,
            )
        subject = request.data.get("subject") or f"Catalogue: {catalogue.title}"
        lines = [f"- {i.sku_snapshot} {i.name_snapshot} | MOQ: {i.moq} {i.unit_snapshot} | {i.currency} {i.price}" for i in catalogue.items.all()]
        body = f"{catalogue.title}\n\n" + "\n".join(lines)
        send_log = CatalogueSendLog.objects.create(
            company=request.company,
            created_by=request.user,
            catalogue=catalogue,
            recipients=recipients,
            subject=subject,
            status=CatalogueSendLog.Status.QUEUED,
        )
        try:
            send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, recipients, fail_silently=False)
            send_log.status = CatalogueSendLog.Status.SENT
            send_log.sent_at = timezone.now()
            send_log.save(update_fields=["status", "sent_at"])
        except Exception as exc:
            send_log.status = CatalogueSendLog.Status.FAILED
            send_log.error = str(exc)
            send_log.save(update_fields=["status", "error"])
        log_action(request.company, request.user, "catalogue.sent", "catalogue", catalogue.id, after={"recipients": recipients, "status": send_log.status})
        return Response(CatalogueSendLogSerializer(send_log).data, status=status.HTTP_201_CREATED)


class HSCodeSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    verified_by_email = serializers.EmailField(source="verified_by.email", read_only=True, default=None)

    class Meta:
        model = HSCode
        fields = [
            "id", "code", "description", "chapter", "heading", "country_code",
            "tariff_notes", "classification_notes", "required_certificates", "permit_requirements",
            "ai_suggested", "verified", "verified_by", "verified_by_email", "verified_at",
            "history", "version", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "verified", "verified_by", "verified_by_email", "verified_at", "history", "created_at", "updated_at"]


class HSCodeViewSet(CompanyViewSet):
    queryset = HSCode.objects.select_related("verified_by").all()
    serializer_class = HSCodeSerializer
    allowed_roles = {"company_admin", "export_manager", "import_officer", "documentation_officer"}
    filterset_fields = ["country_code", "chapter", "verified", "ai_suggested"]
    search_fields = ["code", "description", "chapter", "heading"]

    def perform_create(self, serializer):
        code = serializer.validated_data.get("code", "")
        chapter = serializer.validated_data.get("chapter") or code[:2]
        heading = serializer.validated_data.get("heading") or code[:4]
        obj = serializer.save(
            company=self.request.company,
            created_by=self.request.user,
            chapter=chapter,
            heading=heading,
            history=[{"action": "created", "actor": self.request.user.email, "at": timezone.now().isoformat()}],
        )
        log_action(self.request.company, self.request.user, "hs_code.created", "hs_code", obj.id, after={"code": obj.code})

    @action(detail=True, methods=["post"], url_path="verify")
    def verify(self, request, pk=None):
        obj = self.get_object()
        obj.verified = True
        obj.verified_by = request.user
        obj.verified_at = timezone.now()
        hist = list(obj.history or [])
        hist.append({"action": "verified", "actor": request.user.email, "at": timezone.now().isoformat()})
        obj.history = hist
        obj.save(update_fields=["verified", "verified_by", "verified_at", "history", "updated_at"])
        log_action(request.company, request.user, "hs_code.verified", "hs_code", obj.id, after={"code": obj.code})
        return Response(HSCodeSerializer(obj).data)
