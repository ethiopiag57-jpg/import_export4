from decimal import Decimal
from django.db.models import Sum
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.core.models import round_money
from apps.core.permissions import ensure_company_context
from apps.core.viewsets import CompanySerializerMixin, CompanyViewSet
from apps.costing.models import CostSheet
from apps.inventory.models import WarehouseLocation
from .models import Account, JournalEntry, JournalLine


class WarehouseLocationSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)
    parent_code = serializers.CharField(source="parent.code", read_only=True, default=None)

    class Meta:
        model = WarehouseLocation
        fields = [
            "id", "warehouse", "warehouse_code", "parent", "parent_code",
            "code", "name", "location_type", "capacity_cbm", "is_active",
            "version", "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def validate_warehouse(self, value):
        return self.validate_same_company(value, "warehouse")

    def validate_parent(self, value):
        return self.validate_same_company(value, "parent")


class WarehouseLocationViewSet(CompanyViewSet):
    queryset = WarehouseLocation.objects.select_related("warehouse", "parent")
    serializer_class = WarehouseLocationSerializer
    allowed_roles = {"company_admin", "export_manager", "import_officer"}
    filterset_fields = ["warehouse", "location_type", "is_active", "parent"]
    search_fields = ["code", "name"]


def _account_balances_by_type(company, account_type: str, date_from=None, date_to=None):
    qs = JournalLine.objects.filter(
        company=company,
        entry__status=JournalEntry.Status.POSTED,
        account__account_type=account_type,
    )
    if date_from:
        qs = qs.filter(entry__entry_date__gte=date_from)
    if date_to:
        qs = qs.filter(entry__entry_date__lte=date_to)
    agg = qs.aggregate(dr=Sum("debit_local"), cr=Sum("credit_local"))
    dr = agg["dr"] or Decimal("0.00")
    cr = agg["cr"] or Decimal("0.00")
    if account_type in (Account.AccountType.ASSET, Account.AccountType.COST_OF_SALES, Account.AccountType.EXPENSE):
        return round_money(dr - cr)
    return round_money(cr - dr)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def profit_and_loss_view(request):
    company, _ = ensure_company_context(request)
    if not company:
        return Response({"code": "company_inactive", "message": "No active company.", "fields": {}}, status=403)
    date_from = request.query_params.get("from")
    date_to = request.query_params.get("to")
    income = _account_balances_by_type(company, Account.AccountType.INCOME, date_from, date_to)
    cogs = _account_balances_by_type(company, Account.AccountType.COST_OF_SALES, date_from, date_to)
    expenses = _account_balances_by_type(company, Account.AccountType.EXPENSE, date_from, date_to)
    gross_profit = round_money(income - cogs)
    net_profit = round_money(gross_profit - expenses)
    return Response({
        "from": date_from,
        "to": date_to,
        "revenue": str(income),
        "cost_of_sales": str(cogs),
        "gross_profit": str(gross_profit),
        "operating_expenses": str(expenses),
        "net_profit": str(net_profit),
    })


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def balance_sheet_view(request):
    company, _ = ensure_company_context(request)
    if not company:
        return Response({"code": "company_inactive", "message": "No active company.", "fields": {}}, status=403)
    as_of = request.query_params.get("as_of")
    assets = _account_balances_by_type(company, Account.AccountType.ASSET, None, as_of)
    liabilities = _account_balances_by_type(company, Account.AccountType.LIABILITY, None, as_of)
    equity = _account_balances_by_type(company, Account.AccountType.EQUITY, None, as_of)
    income = _account_balances_by_type(company, Account.AccountType.INCOME, None, as_of)
    cogs = _account_balances_by_type(company, Account.AccountType.COST_OF_SALES, None, as_of)
    expenses = _account_balances_by_type(company, Account.AccountType.EXPENSE, None, as_of)
    current_earnings = round_money(income - cogs - expenses)
    total_liab_equity = round_money(liabilities + equity + current_earnings)
    return Response({
        "as_of": as_of,
        "total_assets": str(assets),
        "total_liabilities": str(liabilities),
        "total_equity": str(equity),
        "current_earnings": str(current_earnings),
        "total_liabilities_and_equity": str(total_liab_equity),
        "is_balanced": assets == total_liab_equity,
    })


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def export_profitability_view(request):
    company, _ = ensure_company_context(request)
    if not company:
        return Response({"code": "company_inactive", "message": "No active company.", "fields": {}}, status=403)
    sheets = CostSheet.objects.filter(company=company).order_by("-created_at")
    rows = []
    tot_rev = Decimal("0.00")
    tot_cost = Decimal("0.00")
    for s in sheets:
        rev = round_money(s.sales_value)
        cost = round_money(s.actual_total_cost if s.actual_total_cost > 0 else s.estimated_total_cost)
        gp = round_money(rev - cost)
        margin = round_money((gp / rev) * Decimal("100")) if rev > 0 else Decimal("0.00")
        tot_rev += rev
        tot_cost += cost
        rows.append({
            "id": str(s.id),
            "title": s.title,
            "currency": s.currency,
            "revenue": str(rev),
            "cost": str(cost),
            "gross_profit": str(gp),
            "gross_margin_pct": str(margin),
        })
    tot_gp = round_money(tot_rev - tot_cost)
    return Response({
        "total_revenue": str(round_money(tot_rev)),
        "total_cost": str(round_money(tot_cost)),
        "total_gross_profit": str(tot_gp),
        "sheets": rows,
    })
