from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.audit.services import emit_event, log_action
from apps.core.exceptions import BusinessRuleError
from apps.core.models import DocumentStatus
from apps.core.permissions import APPROVER_ROLES, has_role
from apps.core.viewsets import CompanySerializerMixin, CompanyViewSet
from apps.documents.services import next_number, render_document_pdf_bytes
from .models import Proforma, ProformaLine, Quotation, QuotationLine, SalesOrder, SalesOrderLine
from .services import (
    convert_proforma_to_sales_order,
    convert_quotation_to_proforma,
    recalculate_sales_doc,
    revise_sales_doc,
    snapshot_buyer,
)


def _create_lines(doc, line_model, fk_name, lines_data, user):
    for item in lines_data:
        p = item["product"]
        line_model.objects.create(
            company=doc.company,
            created_by=user,
            **{fk_name: doc},
            product=p,
            sku_snapshot=p.sku,
            name_snapshot=p.name,
            hs_code_snapshot=p.hs_code,
            unit_snapshot=p.unit,
            quantity=item["quantity"],
            unit_price=item["unit_price"],
        )


class QuotationLineSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = QuotationLine
        fields = [
            "id", "product", "sku_snapshot", "name_snapshot", "hs_code_snapshot",
            "unit_snapshot", "quantity", "unit_price", "line_amount",
        ]
        read_only_fields = ["id", "sku_snapshot", "name_snapshot", "hs_code_snapshot", "unit_snapshot", "line_amount"]

    def validate_product(self, value):
        return self.validate_same_company(value, "product")


class QuotationSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    lines = QuotationLineSerializer(many=True)

    class Meta:
        model = Quotation
        fields = [
            "id", "number", "revision", "status", "buyer", "buyer_name_snapshot", "buyer_address_snapshot",
            "date", "valid_until", "currency", "exchange_rate", "incoterm",
            "subtotal", "discount", "freight", "insurance", "other_charges", "grand_total",
            "amount_in_words", "notes", "rejection_reason", "cancel_reason",
            "parent", "lines", "version", "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "number", "revision", "status", "buyer_name_snapshot", "buyer_address_snapshot",
            "subtotal", "grand_total", "amount_in_words", "rejection_reason", "cancel_reason",
            "parent", "created_at", "updated_at",
        ]

    def validate_buyer(self, value):
        return self.validate_same_company(value, "buyer")

    @transaction.atomic
    def create(self, validated_data):
        lines_data = validated_data.pop("lines", [])
        if not lines_data:
            raise serializers.ValidationError({"lines": ["Add at least one line item."]})
        buyer_name, buyer_addr = snapshot_buyer(validated_data["buyer"])
        doc = Quotation.objects.create(
            **validated_data,
            number=next_number(validated_data["company"], "QT", timezone.now().year),
            buyer_name_snapshot=buyer_name,
            buyer_address_snapshot=buyer_addr,
        )
        _create_lines(doc, QuotationLine, "quotation", lines_data, self.context["request"].user)
        return recalculate_sales_doc(doc)

    @transaction.atomic
    def update(self, instance, validated_data):
        if instance.status != DocumentStatus.DRAFT:
            raise BusinessRuleError("Approved, issued, or closed documents cannot be edited. Create a revision instead.")
        lines_data = validated_data.pop("lines", None)
        if "buyer" in validated_data:
            bname, baddr = snapshot_buyer(validated_data["buyer"])
            instance.buyer_name_snapshot = bname
            instance.buyer_address_snapshot = baddr
        for k, v in validated_data.items():
            setattr(instance, k, v)
        instance.save()
        if lines_data is not None:
            if not lines_data:
                raise serializers.ValidationError({"lines": ["At least one line item is required."]})
            instance.lines.all().delete()
            _create_lines(instance, QuotationLine, "quotation", lines_data, self.context["request"].user)
        return recalculate_sales_doc(instance)


class ProformaLineSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = ProformaLine
        fields = [
            "id", "product", "sku_snapshot", "name_snapshot", "hs_code_snapshot",
            "unit_snapshot", "quantity", "unit_price", "line_amount",
        ]
        read_only_fields = ["id", "sku_snapshot", "name_snapshot", "hs_code_snapshot", "unit_snapshot", "line_amount"]

    def validate_product(self, value):
        return self.validate_same_company(value, "product")


class ProformaSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    lines = ProformaLineSerializer(many=True)

    class Meta:
        model = Proforma
        fields = [
            "id", "number", "revision", "status", "quotation", "buyer",
            "buyer_name_snapshot", "buyer_address_snapshot", "date", "currency",
            "exchange_rate", "incoterm", "port_of_loading", "port_of_discharge",
            "shipping_method", "delivery_date", "payment_terms", "bank",
            "subtotal", "discount", "freight", "insurance", "other_charges", "grand_total",
            "amount_in_words", "notes", "rejection_reason", "cancel_reason",
            "parent", "lines", "version", "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "number", "revision", "status", "buyer_name_snapshot", "buyer_address_snapshot",
            "subtotal", "grand_total", "amount_in_words", "rejection_reason", "cancel_reason",
            "parent", "created_at", "updated_at",
        ]

    def validate_buyer(self, value):
        return self.validate_same_company(value, "buyer")

    def validate_bank(self, value):
        return self.validate_same_company(value, "bank")

    def validate_quotation(self, value):
        return self.validate_same_company(value, "quotation")

    @transaction.atomic
    def create(self, validated_data):
        lines_data = validated_data.pop("lines", [])
        if not lines_data:
            raise serializers.ValidationError({"lines": ["Add at least one line item."]})
        buyer_name, buyer_addr = snapshot_buyer(validated_data["buyer"])
        doc = Proforma.objects.create(
            **validated_data,
            number=next_number(validated_data["company"], "PI", timezone.now().year),
            buyer_name_snapshot=buyer_name,
            buyer_address_snapshot=buyer_addr,
        )
        _create_lines(doc, ProformaLine, "proforma", lines_data, self.context["request"].user)
        return recalculate_sales_doc(doc)

    @transaction.atomic
    def update(self, instance, validated_data):
        if instance.status != DocumentStatus.DRAFT:
            raise BusinessRuleError("Only draft proformas can be edited. Create a revision instead.")
        lines_data = validated_data.pop("lines", None)
        if "buyer" in validated_data:
            bname, baddr = snapshot_buyer(validated_data["buyer"])
            instance.buyer_name_snapshot = bname
            instance.buyer_address_snapshot = baddr
        for k, v in validated_data.items():
            setattr(instance, k, v)
        instance.save()
        if lines_data is not None:
            instance.lines.all().delete()
            _create_lines(instance, ProformaLine, "proforma", lines_data, self.context["request"].user)
        return recalculate_sales_doc(instance)


class SalesOrderLineSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    remaining_qty = serializers.DecimalField(max_digits=18, decimal_places=4, read_only=True)

    class Meta:
        model = SalesOrderLine
        fields = [
            "id", "product", "sku_snapshot", "name_snapshot", "hs_code_snapshot",
            "unit_snapshot", "quantity", "shipped_qty", "remaining_qty", "unit_price", "line_amount",
        ]
        read_only_fields = ["id", "sku_snapshot", "name_snapshot", "hs_code_snapshot", "unit_snapshot", "shipped_qty", "remaining_qty", "line_amount"]

    def validate_product(self, value):
        return self.validate_same_company(value, "product")


class SalesOrderSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    lines = SalesOrderLineSerializer(many=True)

    class Meta:
        model = SalesOrder
        fields = [
            "id", "number", "revision", "status", "proforma", "tender", "buyer",
            "buyer_name_snapshot", "buyer_address_snapshot", "date", "currency",
            "exchange_rate", "incoterm", "port_of_loading", "port_of_discharge",
            "delivery_date", "payment_terms", "over_shipment_tolerance_pct",
            "subtotal", "discount", "freight", "insurance", "other_charges", "grand_total",
            "amount_in_words", "notes", "rejection_reason", "cancel_reason",
            "lines", "version", "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "number", "revision", "status", "buyer_name_snapshot", "buyer_address_snapshot",
            "subtotal", "grand_total", "amount_in_words", "rejection_reason", "cancel_reason",
            "created_at", "updated_at",
        ]

    def validate_buyer(self, value):
        return self.validate_same_company(value, "buyer")

    @transaction.atomic
    def create(self, validated_data):
        lines_data = validated_data.pop("lines", [])
        if not lines_data:
            raise serializers.ValidationError({"lines": ["Add at least one line item."]})
        buyer_name, buyer_addr = snapshot_buyer(validated_data["buyer"])
        doc = SalesOrder.objects.create(
            **validated_data,
            number=next_number(validated_data["company"], "SO", timezone.now().year),
            buyer_name_snapshot=buyer_name,
            buyer_address_snapshot=buyer_addr,
        )
        _create_lines(doc, SalesOrderLine, "sales_order", lines_data, self.context["request"].user)
        return recalculate_sales_doc(doc)


def _render_sales_html(doc, title: str) -> str:
    rows = "".join(
        f"<tr><td>{l.sku_snapshot}</td><td>{l.name_snapshot}</td><td>{l.hs_code_snapshot}</td>"
        f"<td style='text-align:right'>{l.quantity}</td><td>{l.unit_snapshot}</td>"
        f"<td style='text-align:right'>{l.unit_price}</td><td style='text-align:right'>{l.line_amount}</td></tr>"
        for l in doc.lines.all()
    )
    return (
        f"<!doctype html><html><head><meta charset='utf-8'><title>{title} {doc.number}</title>"
        f"<style>body{{font-family:sans-serif;padding:24px;color:#111}}table{{width:100%;border-collapse:collapse;margin-top:16px}}"
        f"th,td{{border:1px solid #ccc;padding:6px 8px;font-size:12px}}th{{background:#f4f4f5;text-align:left}}</style></head><body>"
        f"<h1>{title} — {doc.number} (Rev {doc.revision})</h1>"
        f"<p><strong>Company:</strong> {doc.company.name}</p>"
        f"<p><strong>Buyer:</strong> {doc.buyer_name_snapshot} — {doc.buyer_address_snapshot}</p>"
        f"<p><strong>Date:</strong> {doc.date} | <strong>Incoterm:</strong> {doc.incoterm} | <strong>Currency:</strong> {doc.currency} | <strong>Status:</strong> {doc.status.upper()}</p>"
        f"<table><thead><tr><th>SKU</th><th>Description</th><th>HS</th><th>Qty</th><th>Unit</th><th>Price</th><th>Amount</th></tr></thead><tbody>{rows}</tbody></table>"
        f"<p style='text-align:right'><strong>Subtotal:</strong> {doc.currency} {doc.subtotal}<br>"
        f"<strong>Discount:</strong> {doc.discount} | <strong>Freight:</strong> {doc.freight} | <strong>Insurance:</strong> {doc.insurance} | <strong>Other:</strong> {doc.other_charges}<br>"
        f"<strong>Grand Total: {doc.currency} {doc.grand_total}</strong></p>"
        f"<p><em>{doc.amount_in_words}</em></p></body></html>"
    )


class SalesWorkflowMixin:
    doc_label = "Document"

    def destroy(self, request, *args, **kwargs):
        obj = self.get_object()
        if obj.status != DocumentStatus.DRAFT:
            raise BusinessRuleError("Issued or approved documents cannot be deleted. Cancel with a reason instead.")
        return super().destroy(request, *args, **kwargs)

    @action(detail=True, methods=["post"], url_path="submit")
    def submit(self, request, pk=None):
        doc = self.get_object()
        if doc.status != DocumentStatus.DRAFT:
            raise BusinessRuleError("Only draft documents can be submitted.")
        doc.status = DocumentStatus.SUBMITTED
        doc.save(update_fields=["status"])
        log_action(request.company, request.user, f"{self.doc_label.lower()}.submitted", self.doc_label.lower(), doc.id)
        return Response(self.get_serializer(doc).data)

    @action(detail=True, methods=["post"], url_path="approve")
    def approve(self, request, pk=None):
        if not has_role(request.user, APPROVER_ROLES):
            return Response({"code": "permission_denied", "message": "Only managers or admins can approve.", "fields": {}}, status=403)
        doc = self.get_object()
        if doc.status != DocumentStatus.SUBMITTED:
            raise BusinessRuleError("Only submitted documents can be approved.")
        doc.status = DocumentStatus.APPROVED
        doc.approved_by = request.user
        doc.approved_at = timezone.now()
        doc.save(update_fields=["status", "approved_by", "approved_at"])
        log_action(request.company, request.user, f"{self.doc_label.lower()}.approved", self.doc_label.lower(), doc.id)
        emit_event(request.company, f"{self.doc_label.lower()}.approved", f"{self.doc_label.lower()}.approved:{doc.id}", {"id": str(doc.id)})
        return Response(self.get_serializer(doc).data)

    @action(detail=True, methods=["post"], url_path="reject")
    def reject(self, request, pk=None):
        if not has_role(request.user, APPROVER_ROLES):
            return Response({"code": "permission_denied", "message": "Only managers or admins can reject.", "fields": {}}, status=403)
        reason = (request.data.get("reason") or "").strip()
        if not reason:
            return Response({"code": "validation_error", "message": "Reason is required when rejecting.", "fields": {"reason": ["Required."]}}, status=400)
        doc = self.get_object()
        if doc.status != DocumentStatus.SUBMITTED:
            raise BusinessRuleError("Only submitted documents can be rejected.")
        doc.status = DocumentStatus.DRAFT
        doc.rejection_reason = reason
        doc.save(update_fields=["status", "rejection_reason"])
        log_action(request.company, request.user, f"{self.doc_label.lower()}.rejected", self.doc_label.lower(), doc.id, after={"reason": reason})
        return Response(self.get_serializer(doc).data)

    @action(detail=True, methods=["post"], url_path="issue")
    def issue(self, request, pk=None):
        doc = self.get_object()
        if doc.status != DocumentStatus.APPROVED:
            raise BusinessRuleError("Only approved documents can be issued.")
        doc.status = DocumentStatus.ISSUED
        doc.save(update_fields=["status"])
        log_action(request.company, request.user, f"{self.doc_label.lower()}.issued", self.doc_label.lower(), doc.id)
        return Response(self.get_serializer(doc).data)

    @action(detail=True, methods=["post"], url_path="cancel")
    def cancel(self, request, pk=None):
        reason = (request.data.get("reason") or "").strip()
        if not reason:
            return Response({"code": "validation_error", "message": "Reason is required to cancel.", "fields": {"reason": ["Required."]}}, status=400)
        doc = self.get_object()
        if doc.status in {DocumentStatus.CANCELLED, DocumentStatus.CLOSED}:
            raise BusinessRuleError("Document is already closed or cancelled.")
        doc.status = DocumentStatus.CANCELLED
        doc.cancel_reason = reason
        doc.save(update_fields=["status", "cancel_reason"])
        log_action(request.company, request.user, f"{self.doc_label.lower()}.cancelled", self.doc_label.lower(), doc.id, after={"reason": reason})
        return Response(self.get_serializer(doc).data)

    @action(detail=True, methods=["get"], url_path="pdf")
    def pdf(self, request, pk=None):
        doc = self.get_object()
        html = _render_sales_html(doc, self.doc_label)
        content, content_type, ext = render_document_pdf_bytes(html)
        resp = HttpResponse(content, content_type=content_type)
        resp["Content-Disposition"] = f'inline; filename="{doc.number}-rev{doc.revision}{ext}"'
        return resp


class QuotationViewSet(SalesWorkflowMixin, CompanyViewSet):
    queryset = Quotation.objects.select_related("buyer").prefetch_related("lines")
    serializer_class = QuotationSerializer
    doc_label = "Quotation"
    allowed_roles = {"company_admin", "export_manager", "merchandiser"}
    filterset_fields = ["status", "buyer", "currency", "incoterm"]
    search_fields = ["number", "buyer_name_snapshot"]

    @action(detail=True, methods=["post"], url_path="revise")
    def revise(self, request, pk=None):
        doc = self.get_object()
        new_doc = revise_sales_doc(doc, request.user)
        return Response(QuotationSerializer(new_doc).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="convert")
    def convert(self, request, pk=None):
        doc = self.get_object()
        pi = convert_quotation_to_proforma(doc, request.user)
        return Response(ProformaSerializer(pi).data, status=status.HTTP_201_CREATED)


class ProformaViewSet(SalesWorkflowMixin, CompanyViewSet):
    queryset = Proforma.objects.select_related("buyer", "quotation", "bank").prefetch_related("lines")
    serializer_class = ProformaSerializer
    doc_label = "Proforma"
    allowed_roles = {"company_admin", "export_manager", "merchandiser", "documentation_officer"}
    filterset_fields = ["status", "buyer", "currency", "incoterm"]
    search_fields = ["number", "buyer_name_snapshot"]

    @action(detail=True, methods=["post"], url_path="revise")
    def revise(self, request, pk=None):
        doc = self.get_object()
        new_doc = revise_sales_doc(doc, request.user)
        return Response(ProformaSerializer(new_doc).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="convert")
    def convert(self, request, pk=None):
        doc = self.get_object()
        so = convert_proforma_to_sales_order(doc, request.user)
        return Response(SalesOrderSerializer(so).data, status=status.HTTP_201_CREATED)


class SalesOrderViewSet(SalesWorkflowMixin, CompanyViewSet):
    queryset = SalesOrder.objects.select_related("buyer", "proforma").prefetch_related("lines")
    serializer_class = SalesOrderSerializer
    doc_label = "SalesOrder"
    allowed_roles = {"company_admin", "export_manager", "documentation_officer"}
    filterset_fields = ["status", "buyer", "currency", "incoterm"]
    search_fields = ["number", "buyer_name_snapshot"]
