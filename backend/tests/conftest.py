from datetime import date, timedelta
from decimal import Decimal
import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Company, Membership, RoleChoices, User
from apps.accounting.models import FiscalPeriod
from apps.accounting.services import seed_default_coa
from apps.catalog.models import Product
from apps.inventory.models import TaxRule, Warehouse
from apps.partners.models import Partner


@pytest.fixture
def company_a(db):
    return Company.objects.create(name="Company A PLC", country="ET", base_currency="ETB")


@pytest.fixture
def company_b(db):
    return Company.objects.create(name="Company B Ltd", country="ET", base_currency="ETB")


def make_user(company, email, role=RoleChoices.COMPANY_ADMIN, password="StrongPassword!123"):
    u = User.objects.create_user(email=email, password=password, name=email.split("@")[0])
    Membership.objects.create(user=u, company=company, role=role, is_active=True)
    return u


@pytest.fixture
def admin_a(company_a):
    return make_user(company_a, "admin@a.test", RoleChoices.COMPANY_ADMIN)


@pytest.fixture
def viewer_a(company_a):
    return make_user(company_a, "viewer@a.test", RoleChoices.VIEWER)


@pytest.fixture
def accounts_a(company_a):
    return make_user(company_a, "acct@a.test", RoleChoices.ACCOUNTS_OFFICER)


@pytest.fixture
def merch_a(company_a):
    return make_user(company_a, "merch@a.test", RoleChoices.MERCHANDISER)


@pytest.fixture
def admin_b(company_b):
    return make_user(company_b, "admin@b.test", RoleChoices.COMPANY_ADMIN)


@pytest.fixture
def client_a(admin_a):
    c = APIClient()
    c.force_authenticate(user=admin_a)
    return c


@pytest.fixture
def client_b(admin_b):
    c = APIClient()
    c.force_authenticate(user=admin_b)
    return c


@pytest.fixture
def buyer_a(company_a, admin_a):
    return Partner.objects.create(company=company_a, created_by=admin_a, partner_type="buyer", name="Buyer A", country="DE")


@pytest.fixture
def buyer_b(company_b, admin_b):
    return Partner.objects.create(company=company_b, created_by=admin_b, partner_type="buyer", name="Buyer B", country="US")


@pytest.fixture
def product_a(company_a, admin_a):
    return Product.objects.create(
        company=company_a, created_by=admin_a, sku="SKU-A1", name="Coffee A1",
        hs_code="090111", unit="KG", net_wt=Decimal("60"), gross_wt=Decimal("61"),
        cbm=Decimal("0.09"), cost=Decimal("4.00"), packing_cost=Decimal("0.50"), selling_price=Decimal("6.00"),
    )


@pytest.fixture
def product_b(company_b, admin_b):
    return Product.objects.create(
        company=company_b, created_by=admin_b, sku="SKU-B1", name="Coffee B1",
        hs_code="090111", unit="KG", cost=Decimal("3.00"), selling_price=Decimal("5.00"),
    )


@pytest.fixture
def warehouse_a(company_a, admin_a):
    return Warehouse.objects.create(company=company_a, created_by=admin_a, code="WH1", name="Main WH")


@pytest.fixture
def period_a(company_a, admin_a):
    seed_default_coa(company_a, admin_a)
    return FiscalPeriod.objects.create(
        company=company_a, created_by=admin_a, name="FY2027",
        start_date=date(2027, 1, 1), end_date=date(2027, 12, 31),
    )


@pytest.fixture
def et_tax_rules(company_a, admin_a):
    start = date(2026, 10, 1)
    rules = [
        ("customs_duty", "5.0000", False),
        ("surtax", "10.0000", False),
        ("social_welfare", "3.0000", False),
        ("vat", "15.0000", True),
        ("withholding", "3.0000", True),
    ]
    for tax_type, rate, rec in rules:
        TaxRule.objects.create(
            company=company_a, created_by=admin_a, country_code="ET",
            tax_type=tax_type, hs_code_prefix="", rate_pct=Decimal(rate),
            is_recoverable=rec, start_date=start, source_document="IFS Survey Oct 2026",
        )
