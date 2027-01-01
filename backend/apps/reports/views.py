import csv
import io
from datetime import timedelta
from decimal import Decimal
from django.core.cache import cache
from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from django.utils import timezone
import openpyxl
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounting.services import build_trial_balance
from apps.automation.models import Task
from apps.catalog.models import Product
from apps.core.models import round_money
from apps.core.permissions import ensure_company_context
from apps.finance.models import LetterOfCredit, Payment
from apps.inventory.services import get_bulk_stock_balances
from apps.partners.models import Partner
from apps.purchasing.models import PurchaseOrder
from apps.sales.models import Proforma, Quotation, SalesOrder
from apps.shipping.models import CommercialInvoice, Shipment
from apps.tenders.models import Tender


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def dashboard_view(request):
    company, _membership = ensure_company_context(request)
    if not company:
        return Response({"detail": "No company assigned."}, status=403)
    cache_key = f"dashboard:{company.id}"
    if request.query_params.get("refresh") != "1":
        cached = cache.get(cache_key)
        if cached is not None:
            return Response(cached)
    today = timezone.now().date()
    in_30 = today + timedelta(days=30)

    quotations_count = Quotation.objects.filter(company=company).exclude(status="revised").count()
    proformas_count = Proforma.objects.filter(company=company).exclude(status="revised").count()
    active_orders = SalesOrder.objects.filter(company=company).exclude(status__in=["closed", "cancelled"]).count()
    active_po = PurchaseOrder.objects.filter(company=company).exclude(status__in=["closed", "cancelled"]).count()
    shipments_by_status = list(
        Shipment.objects.filter(company=company).values("status").annotate(count=Count("id")).order_by("status")
    )
    active_shipments = sum(
        row["count"] for row in shipments_by_status if row["status"] not in ("delivered", "closed")
    )
    open_tenders = Tender.objects.filter(company=company, status__in=["identified", "preparing", "submitted"]).count()
    open_tasks = Task.objects.filter(company=company, status__in=["open", "in_progress", "escalated"]).count()

    # Receivables calculation (single aggregated query with minimal columns)
    total_invoiced = Decimal("0.00")
    total_paid = Decimal("0.00")
    overdue_receivables = Decimal("0.00")
    issued_invoices = (
        CommercialInvoice.objects.filter(company=company, status="issued")
        .only("id", "grand_total", "due_date", "invoice_date")
        .annotate(paid_sum=Sum("allocations__amount", filter=Q(allocations__payment__status=Payment.Status.APPROVED)))
    )
    for inv in issued_invoices:
        paid = inv.paid_sum or Decimal("0")
        total_invoiced += inv.grand_total
        total_paid += paid
        bal = inv.grand_total - paid
        if bal > 0 and (inv.due_date or inv.invoice_date) < today:
            overdue_receivables += bal

    lc_deadlines = [
        {
            "id": str(lc.id),
            "number": lc.number,
            "expiry_date": str(lc.expiry_date),
            "latest_ship_date": str(lc.latest_ship_date) if lc.latest_ship_date else None,
            "days_left": (lc.expiry_date - today).days,
        }
        for lc in LetterOfCredit.objects.filter(company=company, status__in=["open", "amended"], expiry_date__lte=in_30)
        .only("id", "number", "expiry_date", "latest_ship_date")
        .order_by("expiry_date")[:10]
    ]

    licence_alerts = [
        {
            "id": str(p.id),
            "name": p.name,
            "partner_type": p.partner_type,
            "licence_expiry": str(p.licence_expiry),
            "days_left": (p.licence_expiry - today).days,
        }
        for p in Partner.objects.filter(company=company, licence_expiry__isnull=False, licence_expiry__lte=today + timedelta(days=60))
        .only("id", "name", "partner_type", "licence_expiry")
        .order_by("licence_expiry")[:10]
    ]

    upcoming_tenders = [
        {"id": str(t.id), "reference": t.reference, "title": t.title, "closing_at": t.closing_at.isoformat()}
        for t in Tender.objects.filter(company=company, status__in=["identified", "preparing"], closing_at__gte=timezone.now())
        .only("id", "reference", "title", "closing_at")
        .order_by("closing_at")[:5]
    ]

    recent_orders = [
        {"id": str(o.id), "number": o.number, "buyer": o.buyer_name_snapshot, "currency": o.currency, "grand_total": str(o.grand_total), "status": o.status, "date": str(o.date)}
        for o in SalesOrder.objects.filter(company=company)
        .only("id", "number", "buyer_name_snapshot", "currency", "grand_total", "status", "date")
        .order_by("-created_at")[:6]
    ]

    payload = {
        "kpis": {
            "quotations": quotations_count,
            "proformas": proformas_count,
            "active_orders": active_orders,
            "active_purchase_orders": active_po,
            "active_shipments": active_shipments,
            "open_tenders": open_tenders,
            "open_tasks": open_tasks,
            "receivables_balance": str(round_money(total_invoiced - total_paid)),
            "overdue_receivables": str(round_money(overdue_receivables)),
            "partners_count": Partner.objects.filter(company=company).count(),
            "products_count": Product.objects.filter(company=company).count(),
        },
        "shipments_by_status": shipments_by_status,
        "lc_deadlines": lc_deadlines,
        "licence_alerts": licence_alerts,
        "upcoming_tenders": upcoming_tenders,
        "recent_orders": recent_orders,
    }
    cache.set(cache_key, payload, timeout=15)
    return Response(payload)


def _export_rows(name: str, headers: list[str], rows: list[list], fmt: str):
    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(headers)
        writer.writerows(rows)
        resp = HttpResponse(buf.getvalue(), content_type="text/csv; charset=utf-8")
        resp["Content-Disposition"] = f'attachment; filename="{name}.csv"'
        return resp
    if fmt == "xlsx":
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = name[:30]
        ws.append(headers)
        for r in rows:
            ws.append(r)
        out = io.BytesIO()
        wb.save(out)
        resp = HttpResponse(out.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        resp["Content-Disposition"] = f'attachment; filename="{name}.xlsx"'
        return resp
    return None


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def report_view(request, name: str):
    company, _membership = ensure_company_context(request)
    if not company:
        return Response({"detail": "No company assigned."}, status=403)
    fmt = (request.query_params.get("export") or request.query_params.get("file_format") or "json").lower()

    if name == "sales-summary":
        qs = SalesOrder.objects.filter(company=company).exclude(status="cancelled")
        buyer = request.query_params.get("buyer")
        if buyer:
            qs = qs.filter(buyer_id=buyer)
        headers = ["Number", "Buyer", "Date", "Incoterm", "Currency", "Grand Total", "Status"]
        rows = [[o.number, o.buyer_name_snapshot, str(o.date), o.incoterm, o.currency, str(o.grand_total), o.status] for o in qs.order_by("-date")[:500]]
    elif name == "export-by-buyer":
        grouped = (
            CommercialInvoice.objects.filter(company=company)
            .exclude(status="cancelled")
            .values("buyer_name_snapshot", "currency")
            .annotate(total=Sum("grand_total"), invoices=Count("id"))
            .order_by("-total")
        )
        headers = ["Buyer", "Currency", "Invoices", "Total Value"]
        rows = [[g["buyer_name_snapshot"], g["currency"], g["invoices"], str(round_money(g["total"] or 0))] for g in grouped]
    elif name == "import-summary":
        qs = PurchaseOrder.objects.filter(company=company).exclude(status="cancelled")
        headers = ["PO Number", "Supplier", "Date", "Incoterm", "Currency", "Grand Total", "Status"]
        rows = [[p.number, p.supplier_name_snapshot, str(p.date), p.incoterm, p.currency, str(p.grand_total), p.status] for p in qs.order_by("-date")[:500]]
    elif name == "stock-valuation":
        headers = ["SKU", "Name", "On Hand", "Reserved", "On Hold", "Available", "Avg Cost", "Stock Value"]
        prods = list(Product.objects.filter(company=company, is_active=True)[:500])
        bal_map = get_bulk_stock_balances(company, prods)
        rows = []
        for prod in prods:
            b = bal_map[prod.id]
            rows.append([prod.sku, prod.name, str(b["on_hand"]), str(b["reserved"]), str(b["on_hold"]), str(b["available"]), str(b["weighted_avg_cost"]), str(b["stock_value"])])
    elif name == "trial-balance":
        tb = build_trial_balance(company, request.query_params.get("period"))
        headers = ["Code", "Account", "Type", "Debit", "Credit", "Balance"]
        rows = [[r["code"], r["name"], r["account_type"], r["debit"], r["credit"], r["balance"]] for r in tb["rows"]]
    elif name == "receivables-ageing":
        today = timezone.now().date()
        headers = ["Invoice", "Buyer", "Currency", "Total", "Paid", "Balance", "Due Date", "Days Overdue"]
        rows = []
        issued = CommercialInvoice.objects.filter(company=company, status="issued").annotate(
            paid_sum=Sum("allocations__amount", filter=Q(allocations__payment__status=Payment.Status.APPROVED))
        )
        for inv in issued:
            paid = inv.paid_sum or Decimal("0")
            bal = round_money(inv.grand_total - paid)
            if bal > 0:
                ref = inv.due_date or inv.invoice_date
                rows.append([inv.number, inv.buyer_name_snapshot, inv.currency, str(inv.grand_total), str(paid), str(bal), str(ref), max((today - ref).days, 0)])
    else:
        return Response({"code": "not_found", "message": f"Unknown report: {name}", "fields": {}}, status=404)

    exported = _export_rows(name, headers, rows, fmt)
    if exported is not None:
        return exported
    return Response({"name": name, "headers": headers, "rows": rows, "count": len(rows)})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def global_search_view(request):
    """Fast company-isolated global search for Ctrl+K Command Palette."""
    company, _ = ensure_company_context(request)
    if not company:
        return Response({"results": []})
    q = (request.query_params.get("q") or "").strip()
    if len(q) < 2:
        return Response({"results": []})

    results = []
    for p in Partner.objects.filter(company=company).filter(Q(name__icontains=q) | Q(tax_id__icontains=q)).only("name", "partner_type", "country")[:5]:
        results.append({"type": "Partner", "title": p.name, "subtitle": f"{p.partner_type.upper()} · {p.country}", "href": "/partners"})
    for prod in Product.objects.filter(company=company).filter(Q(sku__icontains=q) | Q(name__icontains=q) | Q(hs_code__icontains=q)).only("sku", "name", "hs_code")[:5]:
        results.append({"type": "Product", "title": f"{prod.sku} — {prod.name}", "subtitle": f"HS {prod.hs_code or '—'}", "href": "/products"})
    for qt in Quotation.objects.filter(company=company).filter(Q(number__icontains=q) | Q(buyer_name_snapshot__icontains=q)).only("number", "buyer_name_snapshot", "currency", "grand_total")[:4]:
        results.append({"type": "Quotation", "title": qt.number, "subtitle": f"{qt.buyer_name_snapshot} · {qt.currency} {qt.grand_total}", "href": "/sales/quotations"})
    for pi in Proforma.objects.filter(company=company).filter(Q(number__icontains=q) | Q(buyer_name_snapshot__icontains=q)).only("number", "buyer_name_snapshot", "currency", "grand_total")[:4]:
        results.append({"type": "Proforma", "title": pi.number, "subtitle": f"{pi.buyer_name_snapshot} · {pi.currency} {pi.grand_total}", "href": "/sales/proformas"})
    for so in SalesOrder.objects.filter(company=company).filter(Q(number__icontains=q) | Q(buyer_name_snapshot__icontains=q)).only("number", "buyer_name_snapshot", "currency", "grand_total")[:4]:
        results.append({"type": "Sales Order", "title": so.number, "subtitle": f"{so.buyer_name_snapshot} · {so.currency} {so.grand_total}", "href": "/sales/orders"})
    for shp in Shipment.objects.filter(company=company).filter(Q(number__icontains=q) | Q(vessel_or_flight__icontains=q) | Q(bl_or_awb_number__icontains=q)).only("id", "number", "port_of_loading", "port_of_discharge", "status")[:4]:
        results.append({"type": "Shipment", "title": shp.number, "subtitle": f"{shp.port_of_loading} → {shp.port_of_discharge} ({shp.status})", "href": f"/shipments/{shp.id}"})
    for lc in LetterOfCredit.objects.filter(company=company, number__icontains=q).only("number", "currency", "amount", "expiry_date")[:4]:
        results.append({"type": "LC", "title": lc.number, "subtitle": f"{lc.currency} {lc.amount} · Exp {lc.expiry_date}", "href": "/finance"})
    for t in Tender.objects.filter(company=company).filter(Q(reference__icontains=q) | Q(title__icontains=q)).only("reference", "title")[:4]:
        results.append({"type": "Tender", "title": t.reference, "subtitle": t.title, "href": "/tenders"})

    return Response({"results": results[:20]})
