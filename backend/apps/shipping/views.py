import secrets
from decimal import Decimal
from pathlib import Path
from django.conf import settings
from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.audit.services import emit_event, log_action
from apps.core.exceptions import BusinessRuleError
from apps.core.models import DocumentStatus, amount_in_words, round_money
from apps.core.viewsets import CompanySerializerMixin, CompanyViewSet
from apps.documents.services import next_number, render_document_pdf_bytes
from apps.sales.models import SalesOrderLine
from .models import (
    CommercialInvoice,
    CommercialInvoiceLine,
    CostCode,
    FreeTimeRule,
    FreightRate,
    OriginCertificate,
    PackingList,
    PackingListLine,
    Shipment,
    ShipmentCharge,
    ShipmentContainer,
    ShipmentLine,
)
from .services import calculate_chargeable_qty, calculate_demurrage, check_document_consistency


class CostCodeSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = CostCode
        fields = ["id", "code", "name", "group", "split_method", "capitalize_to_stock", "is_active", "version"]
        read_only_fields = ["id"]


class CostCodeViewSet(CompanyViewSet):
    queryset = CostCode.objects.all()
    serializer_class = CostCodeSerializer
    allowed_roles = {"company_admin", "accounts_officer", "export_manager", "import_officer"}
    filterset_fields = ["group", "split_method", "capitalize_to_stock"]


class FreightRateSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = FreightRate
        fields = ["id", "mode", "origin_port", "destination_port", "currency", "rate_per_unit", "minimum_charge", "volumetric_divisor", "start_date", "end_date"]
        read_only_fields = ["id"]


class FreightRateViewSet(CompanyViewSet):
    queryset = FreightRate.objects.all()
    serializer_class = FreightRateSerializer
    allowed_roles = {"company_admin", "export_manager", "import_officer", "accounts_officer"}

    @action(detail=False, methods=["post"], url_path="calculate")
    def calculate(self, request):
        res = calculate_chargeable_qty(
            mode=request.data.get("mode", "air"),
            actual_weight_kg=request.data.get("actual_weight_kg", 0),
            length_cm=request.data.get("length_cm", 0),
            width_cm=request.data.get("width_cm", 0),
            height_cm=request.data.get("height_cm", 0),
            cbm=request.data.get("cbm", 0),
            divisor=request.data.get("divisor", 6000),
        )
        return Response(res)


class FreeTimeRuleSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = FreeTimeRule
        fields = ["id", "carrier_or_port", "charge_type", "free_days", "tiers", "currency"]
        read_only_fields = ["id"]


class FreeTimeRuleViewSet(CompanyViewSet):
    queryset = FreeTimeRule.objects.all()
    serializer_class = FreeTimeRuleSerializer
    allowed_roles = {"company_admin", "export_manager", "import_officer", "accounts_officer"}

    @action(detail=False, methods=["post"], url_path="demurrage")
    def demurrage(self, request):
        res = calculate_demurrage(
            containers=int(request.data.get("containers", 1)),
            free_days=int(request.data.get("free_days", 10)),
            actual_days=int(request.data.get("actual_days", 10)),
            rate_per_day=request.data.get("rate_per_day", 0),
            tiers=request.data.get("tiers"),
        )
        return Response(res)


class ShipmentContainerSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = ShipmentContainer
        fields = ["id", "container_no", "seal_no", "container_type", "gross_weight_kg"]
        read_only_fields = ["id"]


class ShipmentLineSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    product_sku = serializers.CharField(source="product.sku", read_only=True)

    class Meta:
        model = ShipmentLine
        fields = ["id", "order_line", "product", "product_sku", "quantity", "cartons", "net_weight_kg", "gross_weight_kg", "cbm"]
        read_only_fields = ["id", "product_sku"]

    def validate_product(self, value):
        return self.validate_same_company(value, "product")

    def validate_order_line(self, value):
        return self.validate_same_company(value, "order_line")


class ShipmentChargeSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    cost_code_name = serializers.CharField(source="cost_code.name", read_only=True)

    class Meta:
        model = ShipmentCharge
        fields = [
            "id", "cost_code", "cost_code_name", "description", "currency",
            "estimated_amount", "actual_amount", "exchange_rate", "in_stock_cost", "approved", "misc_reason",
        ]
        read_only_fields = ["id", "cost_code_name"]


class ShipmentSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    containers = ShipmentContainerSerializer(many=True, read_only=True)
    lines = ShipmentLineSerializer(many=True, required=False)
    charges = ShipmentChargeSerializer(many=True, read_only=True)
    is_delayed = serializers.SerializerMethodField()

    class Meta:
        model = Shipment
        fields = [
            "id", "number", "direction", "sales_order", "purchase_order", "cnf_agent",
            "mode", "vessel_or_flight", "voyage", "port_of_loading", "port_of_discharge",
            "transit_corridor", "bl_or_awb_number", "single_window_ref",
            "etd", "eta", "status", "timeline", "free_days", "notes", "is_delayed",
            "containers", "lines", "charges", "version", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "number", "timeline", "is_delayed", "created_at", "updated_at"]

    def validate_sales_order(self, value):
        return self.validate_same_company(value, "sales_order")

    def validate_purchase_order(self, value):
        return self.validate_same_company(value, "purchase_order")

    def validate_cnf_agent(self, value):
        return self.validate_same_company(value, "cnf_agent")

    def get_is_delayed(self, obj):
        today = timezone.now().date()
        if obj.status in {Shipment.Status.PLANNED, Shipment.Status.BOOKED} and obj.etd and obj.etd < today:
            return True
        if obj.status == Shipment.Status.DEPARTED and obj.eta and obj.eta < today:
            return True
        return False

    @transaction.atomic
    def create(self, validated_data):
        lines_data = validated_data.pop("lines", [])
        shipment = Shipment.objects.create(
            **validated_data,
            number=next_number(validated_data["company"], "SHP", timezone.now().year),
            timeline=[{"status": Shipment.Status.PLANNED, "at": timezone.now().isoformat()}],
        )
        for item in lines_data:
            ShipmentLine.objects.create(company=shipment.company, created_by=self.context["request"].user, shipment=shipment, **item)
        return shipment


class ShipmentViewSet(CompanyViewSet):
    queryset = Shipment.objects.select_related("sales_order", "purchase_order", "cnf_agent").prefetch_related("containers", "lines__product", "charges__cost_code")
    serializer_class = ShipmentSerializer
    allowed_roles = {"company_admin", "export_manager", "documentation_officer", "import_officer"}
    filterset_fields = ["direction", "mode", "status"]
    search_fields = ["number", "vessel_or_flight", "bl_or_awb_number"]

    @action(detail=True, methods=["post"], url_path="status")
    def update_status(self, request, pk=None):
        shipment = self.get_object()
        new_status = request.data.get("status")
        valid = {c[0] for c in Shipment.Status.choices}
        if new_status not in valid:
            raise BusinessRuleError("Invalid shipment status.")
        shipment.status = new_status
        timeline = list(shipment.timeline or [])
        timeline.append({"status": new_status, "at": timezone.now().isoformat(), "note": request.data.get("note", "")})
        shipment.timeline = timeline
        shipment.save(update_fields=["status", "timeline"])
        log_action(request.company, request.user, "shipment.status_updated", "shipment", shipment.id, after={"status": new_status})
        return Response(ShipmentSerializer(shipment).data)

    @action(detail=True, methods=["post"], url_path="containers")
    def add_container(self, request, pk=None):
        shipment = self.get_object()
        s = ShipmentContainerSerializer(data=request.data, context={"request": request})
        s.is_valid(raise_exception=True)
        c = s.save(company=request.company, created_by=request.user, shipment=shipment)
        return Response(ShipmentContainerSerializer(c).data, status=201)

    @action(detail=True, methods=["post"], url_path="charges")
    def add_charge(self, request, pk=None):
        shipment = self.get_object()
        s = ShipmentChargeSerializer(data=request.data, context={"request": request})
        s.is_valid(raise_exception=True)
        c = s.save(company=request.company, created_by=request.user, shipment=shipment)
        return Response(ShipmentChargeSerializer(c).data, status=201)

    @action(detail=True, methods=["post"], url_path="generate-documents")
    def generate_documents(self, request, pk=None):
        """One-click generation of Commercial Invoice and Packing List from Shipment's Sales Order."""
        import secrets
        shipment = self.get_object()
        so = shipment.sales_order
        if not so:
            raise BusinessRuleError("Link a Sales Order to this shipment first to auto-generate documents.")
        with transaction.atomic():
            lines_to_bill = [l for l in so.lines.select_for_update() if l.quantity - l.shipped_qty > 0]
            if not lines_to_bill:
                raise BusinessRuleError("All sales order lines are already fully invoiced.")
            buyer = so.buyer
            ci = CommercialInvoice.objects.create(
                company=request.company,
                created_by=request.user,
                number=next_number(request.company, "CI", timezone.now().year),
                shipment=shipment,
                buyer=buyer,
                buyer_name_snapshot=so.buyer_name_snapshot,
                buyer_address_snapshot=so.buyer_address_snapshot,
                invoice_date=timezone.now().date(),
                currency=so.currency,
                exchange_rate=so.exchange_rate,
                incoterm=so.incoterm,
                freight=so.freight,
                insurance=so.insurance,
                discount=so.discount,
                other_charges=so.other_charges,
                verification_code=secrets.token_hex(12).upper(),
            )
            pl = PackingList.objects.create(
                company=request.company,
                created_by=request.user,
                number=next_number(request.company, "PL", timezone.now().year),
                shipment=shipment,
            )
            subtotal = Decimal("0.00")
            t_cartons, t_net, t_gross, t_cbm = 0, Decimal("0"), Decimal("0"), Decimal("0")
            for ol in lines_to_bill:
                rem = ol.quantity - ol.shipped_qty
                amt = round_money(rem * ol.unit_price)
                subtotal += amt
                CommercialInvoiceLine.objects.create(
                    company=request.company, created_by=request.user, invoice=ci,
                    order_line=ol, product=ol.product, sku_snapshot=ol.sku_snapshot,
                    name_snapshot=ol.name_snapshot, hs_code_snapshot=ol.hs_code_snapshot,
                    unit_snapshot=ol.unit_snapshot, quantity=rem, unit_price=ol.unit_price, line_amount=amt,
                )
                ol.shipped_qty += rem
                ol.save(update_fields=["shipped_qty"])
                cartons = max(int(rem), 1)
                net = Decimal(cartons) * ol.product.net_wt
                gross = Decimal(cartons) * ol.product.gross_wt
                cbm = Decimal(cartons) * ol.product.cbm
                PackingListLine.objects.create(
                    company=request.company, created_by=request.user, packing_list=pl,
                    product=ol.product, description_snapshot=ol.name_snapshot, cartons=cartons,
                    qty_per_carton=Decimal("1"), net_wt_per_carton=ol.product.net_wt,
                    gross_wt_per_carton=ol.product.gross_wt, cbm_per_carton=ol.product.cbm,
                    total_net_wt=net, total_gross_wt=gross, total_cbm=cbm,
                )
                t_cartons += cartons
                t_net += net
                t_gross += gross
                t_cbm += cbm
            ci.subtotal = round_money(subtotal)
            ci.grand_total = round_money(ci.subtotal - ci.discount + ci.freight + ci.insurance + ci.other_charges)
            ci.amount_in_words = amount_in_words(ci.grand_total, ci.currency)
            ci.save(update_fields=["subtotal", "grand_total", "amount_in_words"])
            pl.total_cartons = t_cartons
            pl.total_net_wt = t_net
            pl.total_gross_wt = t_gross
            pl.total_cbm = t_cbm
            pl.save(update_fields=["total_cartons", "total_net_wt", "total_gross_wt", "total_cbm"])
            log_action(request.company, request.user, "shipment.docs_generated", "shipment", shipment.id, after={"ci": ci.number, "pl": pl.number})
        return Response({"invoice_id": str(ci.id), "invoice_number": ci.number, "packing_list_number": pl.number}, status=201)


class CommercialInvoiceLineSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = CommercialInvoiceLine
        fields = [
            "id", "order_line", "product", "sku_snapshot", "name_snapshot",
            "hs_code_snapshot", "unit_snapshot", "quantity", "unit_price", "line_amount",
        ]
        read_only_fields = ["id", "sku_snapshot", "name_snapshot", "hs_code_snapshot", "unit_snapshot", "line_amount"]

    def validate_product(self, value):
        return self.validate_same_company(value, "product")

    def validate_order_line(self, value):
        return self.validate_same_company(value, "order_line")


class CommercialInvoiceSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    lines = CommercialInvoiceLineSerializer(many=True)
    shipment_number = serializers.CharField(source="shipment.number", read_only=True)

    class Meta:
        model = CommercialInvoice
        fields = [
            "id", "number", "revision", "status", "shipment", "shipment_number", "buyer",
            "buyer_name_snapshot", "buyer_address_snapshot", "lc", "invoice_date", "due_date",
            "currency", "exchange_rate", "incoterm", "subtotal", "discount", "freight",
            "insurance", "other_charges", "grand_total", "amount_in_words",
            "verification_code", "notes", "cancel_reason", "lines", "version", "created_at",
        ]
        read_only_fields = [
            "id", "number", "revision", "status", "shipment_number", "buyer_name_snapshot",
            "buyer_address_snapshot", "subtotal", "grand_total", "amount_in_words",
            "verification_code", "cancel_reason", "created_at",
        ]

    def validate_shipment(self, value):
        return self.validate_same_company(value, "shipment")

    def validate_buyer(self, value):
        return self.validate_same_company(value, "buyer")

    def validate_lc(self, value):
        return self.validate_same_company(value, "lc")

    @transaction.atomic
    def create(self, validated_data):
        lines_data = validated_data.pop("lines", [])
        if not lines_data:
            raise serializers.ValidationError({"lines": ["Add at least one invoice line."]})
        buyer = validated_data["buyer"]
        addr = buyer.addresses.filter(is_primary=True).first() or buyer.addresses.first()
        ci = CommercialInvoice.objects.create(
            **validated_data,
            number=next_number(validated_data["company"], "CI", timezone.now().year),
            buyer_name_snapshot=buyer.name,
            buyer_address_snapshot=addr.address_text if addr else "",
            verification_code=secrets.token_hex(12).upper(),
        )
        subtotal = Decimal("0.00")
        for item in lines_data:
            order_line = item.get("order_line")
            if order_line:
                locked_ol = SalesOrderLine.objects.select_for_update().get(pk=order_line.pk)
                tol = locked_ol.sales_order.over_shipment_tolerance_pct or Decimal("0")
                max_allowed = locked_ol.quantity * (Decimal("1") + tol / Decimal("100"))
                if locked_ol.shipped_qty + item["quantity"] > max_allowed:
                    raise BusinessRuleError(
                        f"Invoice quantity ({item['quantity']}) exceeds remaining order quantity "
                        f"({max_allowed - locked_ol.shipped_qty}) for {locked_ol.sku_snapshot}."
                    )
                locked_ol.shipped_qty += item["quantity"]
                locked_ol.save(update_fields=["shipped_qty"])
            p = item["product"]
            amt = round_money(item["quantity"] * item["unit_price"])
            subtotal += amt
            CommercialInvoiceLine.objects.create(
                company=ci.company,
                created_by=self.context["request"].user,
                invoice=ci,
                order_line=order_line,
                product=p,
                sku_snapshot=p.sku,
                name_snapshot=p.name,
                hs_code_snapshot=p.hs_code,
                unit_snapshot=p.unit,
                quantity=item["quantity"],
                unit_price=item["unit_price"],
                line_amount=amt,
            )
        ci.subtotal = round_money(subtotal)
        ci.grand_total = round_money(ci.subtotal - ci.discount + ci.freight + ci.insurance + ci.other_charges)
        ci.amount_in_words = amount_in_words(ci.grand_total, ci.currency)
        ci.save(update_fields=["subtotal", "grand_total", "amount_in_words"])
        return ci


class CommercialInvoiceViewSet(CompanyViewSet):
    queryset = CommercialInvoice.objects.select_related("shipment", "buyer", "lc").prefetch_related("lines")
    serializer_class = CommercialInvoiceSerializer
    allowed_roles = {"company_admin", "export_manager", "documentation_officer", "accounts_officer"}
    filterset_fields = ["status", "buyer", "shipment", "currency"]
    search_fields = ["number", "buyer_name_snapshot", "verification_code"]

    def update(self, request, *args, **kwargs):
        obj = self.get_object()
        if obj.status != DocumentStatus.DRAFT:
            raise BusinessRuleError("Approved or issued invoices cannot be edited.")
        return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        obj = self.get_object()
        if obj.status != DocumentStatus.DRAFT:
            raise BusinessRuleError("Issued invoices cannot be deleted. Cancel with a reason.")
        return super().destroy(request, *args, **kwargs)

    @action(detail=True, methods=["get"], url_path="consistency-check")
    def consistency_check(self, request, pk=None):
        inv = self.get_object()
        return Response(check_document_consistency(inv))

    @action(detail=True, methods=["post"], url_path="issue")
    def issue(self, request, pk=None):
        inv = self.get_object()
        if inv.status == DocumentStatus.ISSUED:
            raise BusinessRuleError("Invoice is already issued.")
        if inv.status == DocumentStatus.CANCELLED:
            raise BusinessRuleError("Cancelled invoice cannot be issued.")
        # Store frozen rendered snapshot
        html = f"<!doctype html><html><body><h1>Commercial Invoice {inv.number}</h1><p>Buyer: {inv.buyer_name_snapshot}</p><p>Total: {inv.currency} {inv.grand_total}</p><p>Verification: {inv.verification_code}</p></body></html>"
        content, _ctype, ext = render_document_pdf_bytes(html)
        folder = Path(settings.PRIVATE_MEDIA_ROOT) / "issued_invoices" / str(request.company.id)
        folder.mkdir(parents=True, exist_ok=True)
        key = f"issued_invoices/{request.company.id}/{inv.id}{ext}"
        with open(Path(settings.PRIVATE_MEDIA_ROOT) / key, "wb") as fh:
            fh.write(content)
        inv.status = DocumentStatus.ISSUED
        inv.issued_pdf_key = key
        inv.save(update_fields=["status", "issued_pdf_key"])
        log_action(request.company, request.user, "invoice.issued", "commercial_invoice", inv.id, after={"total": str(inv.grand_total)})
        emit_event(request.company, "invoice.issued", f"invoice.issued:{inv.id}", {"invoice_id": str(inv.id)})
        return Response(CommercialInvoiceSerializer(inv).data)

    @action(detail=True, methods=["get"], url_path="pdf")
    def pdf(self, request, pk=None):
        inv = self.get_object()
        if inv.issued_pdf_key:
            path = (Path(settings.PRIVATE_MEDIA_ROOT) / inv.issued_pdf_key).resolve()
            if path.is_file():
                ctype = "application/pdf" if path.suffix == ".pdf" else "text/html; charset=utf-8"
                return HttpResponse(open(path, "rb").read(), content_type=ctype)
        rows = "".join(
            f"<tr><td>{l.sku_snapshot}</td><td>{l.name_snapshot}</td><td>{l.hs_code_snapshot}</td>"
            f"<td>{l.quantity}</td><td>{l.unit_price}</td><td>{l.line_amount}</td></tr>"
            for l in inv.lines.all()
        )
        html = (
            f"<!doctype html><html><body style='font-family:sans-serif;padding:24px'>"
            f"<h1>Commercial Invoice {inv.number}</h1><p>Buyer: {inv.buyer_name_snapshot}</p>"
            f"<p>Date: {inv.invoice_date} | Incoterm: {inv.incoterm} | Verification: {inv.verification_code}</p>"
            f"<table border='1' cellpadding='6' cellspacing='0' style='width:100%'><tr><th>SKU</th><th>Item</th><th>HS</th><th>Qty</th><th>Price</th><th>Amount</th></tr>{rows}</table>"
            f"<p><strong>Total: {inv.currency} {inv.grand_total}</strong></p><p><em>{inv.amount_in_words}</em></p></body></html>"
        )
        content, ctype, _ext = render_document_pdf_bytes(html)
        return HttpResponse(content, content_type=ctype)


class PackingListLineSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = PackingListLine
        fields = [
            "id", "product", "description_snapshot", "carton_range", "cartons",
            "qty_per_carton", "net_wt_per_carton", "gross_wt_per_carton", "cbm_per_carton",
            "total_net_wt", "total_gross_wt", "total_cbm", "marks",
        ]
        read_only_fields = ["id", "description_snapshot", "total_net_wt", "total_gross_wt", "total_cbm"]

    def validate_product(self, value):
        return self.validate_same_company(value, "product")


class PackingListSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    lines = PackingListLineSerializer(many=True)
    shipment_number = serializers.CharField(source="shipment.number", read_only=True)

    class Meta:
        model = PackingList
        fields = [
            "id", "number", "status", "shipment", "shipment_number",
            "total_cartons", "total_net_wt", "total_gross_wt", "total_cbm",
            "shipping_marks", "lines", "version", "created_at",
        ]
        read_only_fields = ["id", "number", "status", "shipment_number", "total_cartons", "total_net_wt", "total_gross_wt", "total_cbm", "created_at"]

    def validate_shipment(self, value):
        return self.validate_same_company(value, "shipment")

    @transaction.atomic
    def create(self, validated_data):
        lines_data = validated_data.pop("lines", [])
        pl = PackingList.objects.create(**validated_data, number=next_number(validated_data["company"], "PL", timezone.now().year))
        t_cartons, t_net, t_gross, t_cbm = 0, Decimal("0"), Decimal("0"), Decimal("0")
        for item in lines_data:
            p = item["product"]
            cartons = int(item["cartons"])
            net = Decimal(cartons) * item.get("net_wt_per_carton", p.net_wt)
            gross = Decimal(cartons) * item.get("gross_wt_per_carton", p.gross_wt)
            cbm = Decimal(cartons) * item.get("cbm_per_carton", p.cbm)
            PackingListLine.objects.create(
                company=pl.company,
                created_by=self.context["request"].user,
                packing_list=pl,
                product=p,
                description_snapshot=p.name,
                carton_range=item.get("carton_range", ""),
                cartons=cartons,
                qty_per_carton=item.get("qty_per_carton", Decimal("1")),
                net_wt_per_carton=item.get("net_wt_per_carton", p.net_wt),
                gross_wt_per_carton=item.get("gross_wt_per_carton", p.gross_wt),
                cbm_per_carton=item.get("cbm_per_carton", p.cbm),
                total_net_wt=net,
                total_gross_wt=gross,
                total_cbm=cbm,
                marks=item.get("marks", ""),
            )
            t_cartons += cartons
            t_net += net
            t_gross += gross
            t_cbm += cbm
        pl.total_cartons = t_cartons
        pl.total_net_wt = t_net
        pl.total_gross_wt = t_gross
        pl.total_cbm = t_cbm
        pl.save(update_fields=["total_cartons", "total_net_wt", "total_gross_wt", "total_cbm"])
        return pl


class PackingListViewSet(CompanyViewSet):
    queryset = PackingList.objects.select_related("shipment").prefetch_related("lines")
    serializer_class = PackingListSerializer
    allowed_roles = {"company_admin", "export_manager", "documentation_officer"}


class OriginCertificateSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    shipment_number = serializers.CharField(source="shipment.number", read_only=True)

    class Meta:
        model = OriginCertificate
        fields = [
            "id", "shipment", "shipment_number", "cert_type", "issuing_body",
            "certificate_number", "issue_date", "origin_country", "destination_country",
            "status", "data_payload", "version", "created_at",
        ]
        read_only_fields = ["id", "shipment_number", "created_at"]

    def validate_shipment(self, value):
        return self.validate_same_company(value, "shipment")


class OriginCertificateViewSet(CompanyViewSet):
    queryset = OriginCertificate.objects.select_related("shipment")
    serializer_class = OriginCertificateSerializer
    allowed_roles = {"company_admin", "export_manager", "documentation_officer"}
