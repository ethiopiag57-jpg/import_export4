from decimal import Decimal
import pytest

from apps.costing.services import calculate_landed_cost
from apps.inventory.services import calculate_import_tax
from apps.shipping.services import calculate_chargeable_qty, calculate_demurrage


@pytest.mark.django_db
def test_stock_ledger_blocks_negative_and_updates(client_a, product_a, warehouse_a):
    # Cannot issue when stock is 0
    bad = client_a.post("/api/v1/stock-moves", {
        "product": str(product_a.id),
        "warehouse": str(warehouse_a.id),
        "move_type": "issue",
        "qty_delta": "-5",
        "move_date": "2027-01-01",
    }, format="json")
    assert bad.status_code == 400

    # Receive 200 @ 100
    good = client_a.post("/api/v1/stock-moves", {
        "product": str(product_a.id),
        "warehouse": str(warehouse_a.id),
        "move_type": "goods_receipt",
        "qty_delta": "200",
        "unit_cost": "100",
        "move_date": "2027-01-01",
    }, format="json")
    assert good.status_code == 201
    move_id = good.data["id"]

    # Stock moves are immutable (PUT/PATCH/DELETE not allowed)
    assert client_a.patch(f"/api/v1/stock-moves/{move_id}", {"qty_delta": "999"}, format="json").status_code == 405
    assert client_a.delete(f"/api/v1/stock-moves/{move_id}").status_code == 405

    # Issue 50 -> balance 150
    issue = client_a.post("/api/v1/stock-moves", {
        "product": str(product_a.id),
        "warehouse": str(warehouse_a.id),
        "move_type": "issue",
        "qty_delta": "50",
        "move_date": "2027-01-02",
    }, format="json")
    assert issue.status_code == 201
    bals = client_a.get("/api/v1/stock-moves/balances")
    row = [r for r in bals.data if r["product_id"] == str(product_a.id)][0]
    assert row["on_hand"] == "150.0000"


@pytest.mark.django_db
def test_ethiopia_import_tax_matches_pdf_section_43(company_a, et_tax_rules):
    # Duty 5% goods on CIF 1,000,000 -> total paid at customs = 272,000
    r5 = calculate_import_tax(company_a, Decimal("1000000"), country_code="ET")
    assert r5["total_paid_at_customs"] == "272000.00"
    assert r5["non_recoverable_total"] == "80000.00"
    assert r5["recoverable_credit_total"] == "192000.00"

    # Duty 35% goods on CIF 1,000,000 -> total paid at customs = 737,750
    r35 = calculate_import_tax(
        company_a, Decimal("1000000"), country_code="ET",
        duty_rate_override=Decimal("35"), override_reason="Test 35% band",
    )
    assert r35["total_paid_at_customs"] == "737750.00"


def test_landed_cost_matches_pdf_section_30():
    res = calculate_landed_cost(
        items=[
            {"name": "Item A", "qty": 1000, "unit_price_fx": 5, "weight_kg": 2000},
            {"name": "Item B", "qty": 500, "unit_price_fx": 10, "weight_kg": 500},
        ],
        charges=[
            {"name": "Freight", "amount": 1000, "currency_is_local": False, "method": "weight"},
            {"name": "Insurance", "amount": 100, "currency_is_local": False, "method": "value"},
            {"name": "Duty A+B", "amount": 166500, "currency_is_local": True, "method": "weight"},
            {"name": "Local Charges", "amount": 55500, "currency_is_local": True, "method": "value"},
        ],
        exchange_rate=Decimal("150"),
    )
    assert res["total_landed_cost"] == "1887000.00"


def test_freight_and_demurrage_match_pdf_section_42():
    air = calculate_chargeable_qty("air", actual_weight_kg=500, cbm=Decimal("4"))
    assert air["volume_kg"] == "666.67"
    assert air["chargeable_qty"] == "666.67"

    lcl = calculate_chargeable_qty("sea_lcl", actual_weight_kg=500, cbm=Decimal("4"))
    assert lcl["chargeable_qty"] == "4.00"

    dem = calculate_demurrage(containers=2, free_days=10, actual_days=14, rate_per_day=Decimal("25"))
    assert dem["total_charge"] == "200.00"
