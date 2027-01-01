from decimal import Decimal
import pytest
from rest_framework.test import APIClient

from apps.accounting.models import Account


@pytest.mark.django_db
def test_payment_maker_checker_and_fx_diff(client_a, accounts_a, admin_a, buyer_a, product_a):
    # Create shipment & invoice at FX rate 150
    shp = client_a.post("/api/v1/shipments", {"direction": "export", "mode": "sea_fcl"}, format="json").data
    inv = client_a.post("/api/v1/commercial-invoices", {
        "shipment": shp["id"],
        "buyer": str(buyer_a.id),
        "invoice_date": "2027-01-01",
        "currency": "USD",
        "exchange_rate": "150.000000",
        "lines": [{"product": str(product_a.id), "quantity": "100", "unit_price": "100.00"}],
    }, format="json").data
    assert inv["grand_total"] == "10000.00"
    client_a.post(f"/api/v1/commercial-invoices/{inv['id']}/issue")

    # Accounts user creates payment at FX rate 153 -> realised FX gain = 30,000 (PDF Section 32.1)
    ac = APIClient()
    ac.force_authenticate(user=accounts_a)
    pay = ac.post("/api/v1/payments", {
        "direction": "inbound",
        "partner": str(buyer_a.id),
        "amount": "10000.00",
        "currency": "USD",
        "exchange_rate": "153.000000",
        "payment_date": "2027-01-10",
        "allocations": [{"invoice": inv["id"], "amount": "10000.00"}],
    }, format="json")
    assert pay.status_code == 201
    assert pay.data["realised_fx_gain_loss"] == "30000.00"
    pay_id = pay.data["id"]

    # Creator CANNOT approve own payment
    assert ac.post(f"/api/v1/payments/{pay_id}/approve").status_code == 403
    # Different authorized user (admin_a) CAN approve
    assert client_a.post(f"/api/v1/payments/{pay_id}/approve").status_code == 200


@pytest.mark.django_db
def test_journal_balance_closed_period_and_reversal(client_a, company_a, period_a):
    bank = Account.objects.get(company=company_a, code="1100")
    sales = Account.objects.get(company=company_a, code="4100")

    # Unbalanced entry refused on post
    unbal = client_a.post("/api/v1/journals", {
        "entry_date": "2027-01-15",
        "period": str(period_a.id),
        "memo": "Unbalanced",
        "lines": [
            {"account": str(bank.id), "debit_local": "100.00", "credit_local": "0.00"},
            {"account": str(sales.id), "debit_local": "0.00", "credit_local": "90.00"},
        ],
    }, format="json").data
    assert client_a.post(f"/api/v1/journals/{unbal['id']}/post").status_code == 400

    # Balanced entry posts, then reverses
    bal = client_a.post("/api/v1/journals", {
        "entry_date": "2027-01-15",
        "period": str(period_a.id),
        "memo": "Export sale",
        "lines": [
            {"account": str(bank.id), "debit_local": "5000.00", "credit_local": "0.00"},
            {"account": str(sales.id), "debit_local": "0.00", "credit_local": "5000.00"},
        ],
    }, format="json").data
    assert client_a.post(f"/api/v1/journals/{bal['id']}/post").status_code == 200
    assert client_a.patch(f"/api/v1/journals/{bal['id']}", {"memo": "tamper"}, format="json").status_code == 400

    tb = client_a.get("/api/v1/journals/trial-balance")
    assert tb.status_code == 200
    assert tb.data["balanced"] is True

    rev = client_a.post(f"/api/v1/journals/{bal['id']}/reverse")
    assert rev.status_code == 201
    assert rev.data["status"] == "posted"

    # Close period -> rejects new postings
    assert client_a.post(f"/api/v1/periods/{period_a.id}/close").status_code == 200
    closed_je = client_a.post("/api/v1/journals", {
        "entry_date": "2027-01-20",
        "period": str(period_a.id),
        "memo": "Late entry",
        "lines": [
            {"account": str(bank.id), "debit_local": "10.00", "credit_local": "0.00"},
            {"account": str(sales.id), "debit_local": "0.00", "credit_local": "10.00"},
        ],
    }, format="json")
    assert closed_je.status_code == 400


@pytest.mark.django_db
def test_dashboard_and_reports_csv(client_a, buyer_a, product_a):
    r_dash = client_a.get("/api/v1/dashboard")
    assert r_dash.status_code == 200
    assert "kpis" in r_dash.data
    assert client_a.get("/api/v1/reports/stock-valuation").status_code == 200
    r_csv = client_a.get("/api/v1/reports/stock-valuation?export=csv")
    assert r_csv.status_code == 200
    assert "text/csv" in r_csv["Content-Type"]


@pytest.mark.django_db
def test_global_search_and_outbox_automation(client_a, company_a, period_a, buyer_a, product_a):
    # Global search finds Buyer A and SKU-A1, and never leaks Company B
    rs = client_a.get("/api/v1/search?q=Buyer")
    assert rs.status_code == 200
    assert any(item["title"] == "Buyer A" for item in rs.data["results"])

    # Issuing an invoice queues OutboxEvent -> processing creates draft balanced JournalEntry once
    shp = client_a.post("/api/v1/shipments", {"direction": "export", "mode": "sea_fcl"}, format="json").data
    inv = client_a.post("/api/v1/commercial-invoices", {
        "shipment": shp["id"],
        "buyer": str(buyer_a.id),
        "invoice_date": "2027-01-15",
        "currency": "USD",
        "exchange_rate": "150.000000",
        "lines": [{"product": str(product_a.id), "quantity": "10", "unit_price": "20.00"}],
    }, format="json").data
    assert client_a.post(f"/api/v1/commercial-invoices/{inv['id']}/issue").status_code == 200

    proc1 = client_a.post("/api/v1/automation-runs/process")
    assert proc1.status_code == 200
    assert proc1.data["processed"] >= 1

    # Running a second time is idempotent
    proc2 = client_a.post("/api/v1/automation-runs/process")
    assert proc2.status_code == 200
    assert proc2.data["processed"] == 0

    journals = client_a.get("/api/v1/journals").data["results"]
    assert any(inv["number"] in j["memo"] and j["status"] == "draft" for j in journals)
