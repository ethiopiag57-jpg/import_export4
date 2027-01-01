from decimal import Decimal
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.audit.services import log_action
from apps.core.exceptions import BusinessRuleError
from apps.core.models import DocumentStatus, Incoterms2020, amount_in_words, round_money
from apps.core.permissions import ensure_company_context
from apps.core.viewsets import CompanySerializerMixin, CompanyViewSet
from apps.documents.services import next_number
from apps.finance.models import Payment, PaymentAllocation
from apps.inventory.models import StockReservation, Warehouse
from apps.shipping.models import CommercialInvoice, Shipment
from .models import BuyerInquiry, Quotation, QuotationLine, SalesOrder


class BuyerInquirySerializer(CompanySerializerMixin, serializers.ModelSerializer):
    buyer_name = serializers.CharField(source="buyer.name", read_only=True)
    product_sku = serializers.CharField(source="product.sku", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)
    quotation_number = serializers.CharField(source="converted_quotation.number", read_only=True, default=None)

    class Meta:
        model = BuyerInquiry
        fields = [
            "id", "number", "buyer", "buyer_name", "country",
            "product", "product_sku", "product_name", "quantity",
            "required_quality", "packaging", "target_price", "currency",
            "delivery_destination", "required_delivery_date", "payment_preference",
            "status", "converted_quotation", "quotation_number", "notes",
            "version", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "number", "status", "converted_quotation", "created_at", "updated_at"]

    def validate_buyer(self, value):
        return self.validate_same_company(value, "buyer")

    def validate_product(self, value):
        return self.validate_same_company(value, "product")

    def create(self, validated_data):
        company = validated_data["company"]
        country = validated_data.get("country") or validated_data["buyer"].country
        return BuyerInquiry.objects.create(
            **validated_data,
            country=country,
            number=next_number(company, "INQ", timezone.now().year),
        )


class BuyerInquiryViewSet(CompanyViewSet):
    queryset = BuyerInquiry.objects.select_related("buyer", "product", "converted_quotation")
    serializer_class = BuyerInquirySerializer
    required_feature = "export"
    allowed_roles = {"company_admin", "export_manager", "merchandiser"}
    filterset_fields = ["status", "buyer", "currency", "country"]
    search_fields = ["number", "buyer__name", "product__sku", "product__name"]

    @action(detail=True, methods=["post"], url_path="convert-to-quotation")
    def convert_to_quotation(self, request, pk=None):
        inq = self.get_object()
        if inq.converted_quotation_id:
            raise BusinessRuleError("Inquiry has already been converted to a quotation.")
        incoterm = request.data.get("incoterm", Incoterms2020.FOB)
        with transaction.atomic():
            line_amt = round_money(inq.quantity * inq.target_price)
            qt = Quotation.objects.create(
                company=inq.company,
                created_by=request.user,
                number=next_number(inq.company, "QT", timezone.now().year),
                buyer=inq.buyer,
                buyer_name_snapshot=inq.buyer.name,
                date=timezone.now().date(),
                currency=inq.currency,
                incoterm=incoterm,
                subtotal=line_amt,
                grand_total=line_amt,
                amount_in_words=amount_in_words(line_amt, inq.currency),
                notes=f"Created from Buyer Inquiry {inq.number}. {inq.notes}".strip(),
            )
            QuotationLine.objects.create(
                company=inq.company,
                created_by=request.user,
                quotation=qt,
                product=inq.product,
                sku_snapshot=inq.product.sku,
                name_snapshot=inq.product.name,
                hs_code_snapshot=inq.product.hs_code,
                unit_snapshot=inq.product.unit,
                quantity=inq.quantity,
                unit_price=inq.target_price,
                line_amount=line_amt,
            )
            inq.status = BuyerInquiry.Status.QUOTED
            inq.converted_quotation = qt
            inq.save(update_fields=["status", "converted_quotation", "updated_at"])
            log_action(inq.company, request.user, "inquiry.converted_to_quotation", "buyer_inquiry", inq.id, after={"quotation_id": str(qt.id)})
        return Response({"inquiry_id": str(inq.id), "quotation_id": str(qt.id), "quotation_number": qt.number}, status=status.HTTP_201_CREATED)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def sales_order_fulfillment_view(request, pk):
    company, _ = ensure_company_context(request)
    if not company:
        return Response({"code": "company_inactive", "message": "No active company.", "fields": {}}, status=403)
    so = SalesOrder.objects.filter(pk=pk, company=company).first()
    if not so:
        return Response({"code": "not_found", "message": "Sales order not found.", "fields": {}}, status=404)
    new_status = request.data.get("fulfillment_status", "")
    valid = {c[0] for c in SalesOrder.FulfillmentStatus.choices}
    if new_status not in valid:
        raise BusinessRuleError(f"Invalid fulfillment status '{new_status}'.")
    so.fulfillment_status = new_status
    so.save(update_fields=["fulfillment_status", "updated_at"])
    log_action(company, request.user, "sales_order.fulfillment_updated", "sales_order", so.id, after={"fulfillment_status": new_status})
    return Response({"id": str(so.id), "number": so.number, "fulfillment_status": so.fulfillment_status})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def sales_order_reserve_stock_view(request, pk):
    company, _ = ensure_company_context(request)
    if not company:
        return Response({"code": "company_inactive", "message": "No active company.", "fields": {}}, status=403)
    so = SalesOrder.objects.filter(pk=pk, company=company).prefetch_related("lines__product").first()
    if not so:
        return Response({"code": "not_found", "message": "Sales order not found.", "fields": {}}, status=404)
    warehouse_id = request.data.get("warehouse")
    wh = Warehouse.objects.filter(pk=warehouse_id, company=company).first()
    if not wh:
        raise BusinessRuleError("Valid warehouse in your company is required.")
    created = 0
    with transaction.atomic():
        for line in so.lines.all():
            remaining = line.remaining_qty
            if remaining > 0:
                StockReservation.objects.create(
                    company=company,
                    created_by=request.user,
                    product=line.product,
                    warehouse=wh,
                    sales_order_line=line,
                    quantity=remaining,
                    is_active=True,
                )
                created += 1
        so.fulfillment_status = SalesOrder.FulfillmentStatus.STOCK_RESERVED
        so.save(update_fields=["fulfillment_status", "updated_at"])
        log_action(company, request.user, "sales_order.stock_reserved", "sales_order", so.id, after={"reservations": created})
    return Response({"id": str(so.id), "reservations_created": created, "fulfillment_status": so.fulfillment_status})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def export_dashboard_view(request):
    company, _ = ensure_company_context(request)
    if not company:
        return Response({"code": "company_inactive", "message": "No active company.", "fields": {}}, status=403)
    inquiries = BuyerInquiry.objects.filter(company=company)
    quotations = Quotation.objects.filter(company=company)
    orders = SalesOrder.objects.filter(company=company)
    shipments = Shipment.objects.filter(company=company, direction="export")

    expected = CommercialInvoice.objects.filter(
        company=company, status__in=[DocumentStatus.ISSUED, DocumentStatus.CLOSED]
    ).aggregate(total=Sum("grand_total"))["total"] or Decimal("0.00")
    received = PaymentAllocation.objects.filter(
        company=company, payment__direction=Payment.Direction.INBOUND, payment__status=Payment.Status.APPROVED
    ).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    outstanding = max(Decimal("0.00"), round_money(expected - received))

    return Response({
        "buyer_inquiries": inquiries.count(),
        "pending_quotations": quotations.filter(status__in=[DocumentStatus.DRAFT, DocumentStatus.SUBMITTED]).count(),
        "approved_quotations": quotations.filter(status=DocumentStatus.APPROVED).count(),
        "confirmed_export_orders": orders.filter(status__in=[DocumentStatus.APPROVED, DocumentStatus.ISSUED]).count(),
        "orders_awaiting_packing": orders.filter(fulfillment_status__in=[SalesOrder.FulfillmentStatus.CONFIRMED, SalesOrder.FulfillmentStatus.STOCK_RESERVED, SalesOrder.FulfillmentStatus.PREPARATION]).count(),
        "orders_ready_for_shipment": orders.filter(fulfillment_status=SalesOrder.FulfillmentStatus.SHIPMENT_READY).count(),
        "active_shipments": shipments.exclude(status__in=[Shipment.Status.DELIVERED, Shipment.Status.CLOSED]).count(),
        "delivered_shipments": shipments.filter(status__in=[Shipment.Status.DELIVERED, Shipment.Status.CLOSED]).count(),
        "expected_export_proceeds": str(round_money(expected)),
        "received_export_payments": str(round_money(received)),
        "outstanding_export_payments": str(outstanding),
    })
