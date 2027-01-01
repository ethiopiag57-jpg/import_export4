from decimal import Decimal
import pytest

from apps.accounting.models import Account
from apps.costing.models import CostSheet


@pytest.mark.django_db
def test_warehouse_location_hierarchy_and_isolation(client_a, client_b, warehouse_a):
    zone = client_a.post("/api/v1/warehouse-locations", {
        "warehouse": str(warehouse_a.id), "code": "ZONE-A", "name": "Zone A", "location_type": "zone",
    }, format="json")
    assert zone.status_code == 201
    rack = client_a.post("/api/v1/warehouse-locations", {
        "warehouse": str(warehouse_a.id), "parent": zone.data["id"], "code": "RACK-01", "name": "Rack 01", "location_type": "rack",
    }, format="json")
    assert rack.status_code == 201
    shelf = client_a.post("/api/v1/warehouse-locations", {
        "warehouse": str(warehouse_a.id), "parent": rack.data["id"], "code": "SHELF-01", "name": "Shelf 01", "location_type": "shelf",
    }, format="json")
    assert shelf.status_code == 201
    assert shelf.data["parent_code"] == "RACK-01"

    # Cross-company isolation
    assert client_b.get(f"/api/v1/warehouse-locations/{zone.data['id']}").status_code == 404


@pytest.mark.django_db
def test_profit_and_loss_balance_sheet_and_export_profitability(client_a, company_a, period_a):
    cash = Account.objects.filter(company=company_a, account_type="asset").first()
    income = Account.objects.filter(company=company_a, account_type="income").first()
    if cash and income:
        je = client_a.post("/api/v1/journals", {
            "entry_date": "2027-01-15",
            "period": str(period_a.id),
            "memo": "Export sale",
            "lines": [
                {"account": str(cash.id), "debit_local": "10000.00", "credit_local": "0.00"},
                {"account": str(income.id), "debit_local": "0.00", "credit_local": "10000.00"},
            ],
        }, format="json")
        assert je.status_code == 201
        assert client_a.post(f"/api/v1/journals/{je.data['id']}/post").status_code == 200

        pnl = client_a.get("/api/v1/accounting/profit-and-loss")
        assert pnl.status_code == 200
        assert Decimal(pnl.data["revenue"]) == Decimal("10000.00")

        bs = client_a.get("/api/v1/accounting/balance-sheet")
        assert bs.status_code == 200
        assert bs.data["is_balanced"] is True

    CostSheet.objects.create(
        company=company_a, title="Coffee Lot 1", currency="USD",
        sales_value=Decimal("10000.00"), estimated_total_cost=Decimal("7500.00"),
    )
    prof = client_a.get("/api/v1/costing/export-profitability")
    assert prof.status_code == 200
    assert Decimal(prof.data["total_gross_profit"]) == Decimal("2500.00")
