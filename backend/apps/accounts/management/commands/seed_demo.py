from datetime import date, timedelta
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.accounts.models import (
    Company,
    CompanyRegistration,
    CompanySubscription,
    Membership,
    RoleChoices,
    SubscriptionPlan,
    User,
)
from apps.accounting.models import FiscalPeriod
from apps.accounting.services import seed_default_coa
from apps.automation.models import AutomationRule, Task
from apps.catalog.models import Product
from apps.documents.models import CountryRule
from apps.finance.models import LetterOfCredit
from apps.inventory.models import StockMove, TaxRule, Warehouse
from apps.inventory.services import record_stock_move
from apps.partners.models import BankAccount, Partner, PartnerAddress, PartnerContact
from apps.core.crypto import encrypt_value
from apps.sales.models import Quotation, QuotationLine
from apps.sales.services import recalculate_sales_doc
from apps.shipping.models import CostCode, Shipment
from apps.tenders.models import Tender


class Command(BaseCommand):
    help = "Seed local demo data for T Docs 2.0 development"

    def handle(self, *args, **options):
        today = timezone.now().date()
        company, _ = Company.objects.get_or_create(
            name="Abyssinia Trade PLC",
            defaults={
                "country": "ET",
                "base_currency": "ETB",
                "email": "info@abyssiniatrade.example",
                "address": "Bole Sub-City, Addis Ababa, Ethiopia",
                "tin": "0048291042",
                "trade_licence_no": "TL-AA-2026-8841",
                "trade_licence_expiry": today + timedelta(days=180),
                "nbe_account_no": "NBE-1000-445210",
                "signature_name": "Managing Director",
            },
        )
        admin_user, created = User.objects.get_or_create(
            email="admin@tdocs.local",
            defaults={"name": "Admin User", "is_staff": True, "is_superuser": True},
        )
        if created:
            admin_user.set_password("ChangeMe!2027")
            admin_user.save()
        Membership.objects.get_or_create(
            user=admin_user,
            defaults={"company": company, "role": RoleChoices.COMPANY_ADMIN, "is_active": True},
        )

        # Second demo user (Accounts Officer) for maker-checker demo
        acct_user, acct_created = User.objects.get_or_create(
            email="accounts@tdocs.local",
            defaults={"name": "Accounts Officer"},
        )
        if acct_created:
            acct_user.set_password("ChangeMe!2027")
            acct_user.save()
        Membership.objects.get_or_create(
            user=acct_user,
            defaults={"company": company, "role": RoleChoices.ACCOUNTS_OFFICER, "is_active": True},
        )

        # Seed default Chart of Accounts + current fiscal period
        seed_default_coa(company, admin_user)
        FiscalPeriod.objects.get_or_create(
            company=company,
            name="FY 2027",
            defaults={"start_date": date(2027, 1, 1), "end_date": date(2027, 12, 31)},
        )

        # Dated country rules (from PDF Sections 20-21)
        CountryRule.objects.get_or_create(
            company=company, country_code="ET", rule_type="fx_surrender", code="goods",
            defaults={"name": "Goods Exporter FX Surrender (NBE FXD/04/2026)", "rate": Decimal("50.0000"), "start_date": date(2026, 1, 1), "source_document": "NBE Directive FXD/04/2026", "verified_by": "Demo Seed - Verify with bank"},
        )
        CountryRule.objects.get_or_create(
            company=company, country_code="ET", rule_type="fx_surrender", code="service",
            defaults={"name": "Service Exporter FX Surrender (NBE FXD/04/2026)", "rate": Decimal("0.0000"), "start_date": date(2026, 1, 1), "source_document": "NBE Directive FXD/04/2026", "verified_by": "Demo Seed - Verify with bank"},
        )
        CountryRule.objects.get_or_create(
            company=company, country_code="BD", rule_type="cash_incentive", code="general_fy27",
            defaults={"name": "Bangladesh Export Cash Incentive FY27", "rate": Decimal("5.0000"), "start_date": date(2026, 7, 1), "end_date": date(2027, 6, 30), "source_document": "Bangladesh Cash Incentive Circular FY27", "verified_by": "Demo Seed - Confirm sector rate"},
        )

        # Dated import tax rules (Ethiopia IFS Oct 2026 reference — confirm with Customs)
        tax_seed = [
            ("customs_duty", "", Decimal("5.0000"), False, "IFS Survey Oct 2026 (confirm tariff per HS)"),
            ("surtax", "", Decimal("10.0000"), False, "IFS Survey Oct 2026 (goods >= 25% duty)"),
            ("social_welfare", "", Decimal("3.0000"), False, "IFS Survey Oct 2026 (non-surtax goods)"),
            ("vat", "", Decimal("15.0000"), True, "IFS Survey Oct 2026 (recoverable VAT)"),
            ("withholding", "", Decimal("3.0000"), True, "IFS Survey Oct 2026 (creditable WHT)"),
        ]
        for t_type, prefix, rate, rec, src in tax_seed:
            TaxRule.objects.get_or_create(
                company=company, country_code="ET", tax_type=t_type, hs_code_prefix=prefix,
                start_date=date(2026, 10, 1),
                defaults={"rate_pct": rate, "is_recoverable": rec, "source_document": src, "verified_by": "Demo Seed"},
            )

        # Partners
        buyer, _ = Partner.objects.get_or_create(
            company=company, name="Nordic Roasters GmbH", partner_type="buyer",
            defaults={"country": "DE", "email": "buying@nordicroasters.example", "tax_id": "DE294810294"},
        )
        PartnerAddress.objects.get_or_create(
            company=company, partner=buyer, kind="billing",
            defaults={"address_text": "Speicherstadt 14, 20457 Hamburg, Germany", "city": "Hamburg", "country": "DE", "is_primary": True},
        )
        PartnerContact.objects.get_or_create(
            company=company, partner=buyer, person="Lukas Weber",
            defaults={"title": "Head of Sourcing", "email": "l.weber@nordicroasters.example", "is_primary": True},
        )
        supplier, _ = Partner.objects.get_or_create(
            company=company, name="Shanghai Textile Machinery Co.", partner_type="supplier",
            defaults={"country": "CN", "email": "sales@shmachinery.example", "tax_id": "CN91310000"},
        )
        cnf, _ = Partner.objects.get_or_create(
            company=company, name="Djibouti Corridor C&F", partner_type="cnf",
            defaults={"country": "DJ", "port": "Djibouti Doraleh", "cnf_registration_no": "CF-DJ-441A", "licence_expiry": today + timedelta(days=25)},
        )
        BankAccount.objects.get_or_create(
            company=company, partner=buyer, bank_name="Commerzbank AG",
            defaults={"branch": "Hamburg", "account_no_encrypted": encrypt_value("DE89370400440532013000"), "account_no_last4": "3000", "swift_code": "COBADEFFXXX", "currency": "USD", "is_default": True},
        )

        # Products
        p1, _ = Product.objects.get_or_create(
            company=company, sku="COF-YRG-G1",
            defaults={
                "name": "Yirgacheffe Washed Coffee Grade 1", "category": "Coffee", "hs_code": "090111",
                "unit": "KG", "net_wt": Decimal("60.0"), "gross_wt": Decimal("60.8"), "cbm": Decimal("0.095"),
                "cost": Decimal("4.80"), "packing_cost": Decimal("0.20"), "selling_price": Decimal("6.40"),
                "avg_daily_use": Decimal("50"), "lead_time_days": 30, "safety_stock": Decimal("500"),
            },
        )
        p2, _ = Product.objects.get_or_create(
            company=company, sku="SES-WHT-99",
            defaults={
                "name": "Whitish Humera Sesame Seeds", "category": "Oilseeds", "hs_code": "120740",
                "unit": "KG", "net_wt": Decimal("50.0"), "gross_wt": Decimal("50.5"), "cbm": Decimal("0.075"),
                "cost": Decimal("1.45"), "packing_cost": Decimal("0.05"), "selling_price": Decimal("1.95"),
                "avg_daily_use": Decimal("100"), "lead_time_days": 20, "safety_stock": Decimal("800"),
            },
        )

        # Warehouse & opening stock
        wh, _ = Warehouse.objects.get_or_create(company=company, code="ADD-01", defaults={"name": "Addis Central Warehouse", "location": "Kality"})
        if not StockMove.objects.filter(company=company, product=p1).exists():
            record_stock_move(company, admin_user, p1, wh, StockMove.MoveType.GOODS_RECEIPT, Decimal("12000"), unit_cost=Decimal("5.00"), reason="Opening stock")
        if not StockMove.objects.filter(company=company, product=p2).exists():
            record_stock_move(company, admin_user, p2, wh, StockMove.MoveType.GOODS_RECEIPT, Decimal("8000"), unit_cost=Decimal("1.50"), reason="Opening stock")

        # Cost Codes
        for code, name, grp, method, cap in [
            ("FRT-SEA", "Ocean Freight", "main_freight", "weight", True),
            ("INS-CRG", "Cargo Insurance", "insurance", "value", True),
            ("PRT-THC", "Terminal Handling", "port_corridor", "cbm", True),
            ("CNF-FEE", "C&F Clearing Fee", "service", "value", True),
            ("DEM-DLY", "Avoidable Demurrage", "delay", "none", False),
        ]:
            CostCode.objects.get_or_create(company=company, code=code, defaults={"name": name, "group": grp, "split_method": method, "capitalize_to_stock": cap})

        # Sample Quotation
        if not Quotation.objects.filter(company=company).exists():
            qt = Quotation.objects.create(
                company=company, created_by=admin_user, number="QT-2027-00001", buyer=buyer,
                buyer_name_snapshot=buyer.name, buyer_address_snapshot="Speicherstadt 14, Hamburg",
                date=today, valid_until=today + timedelta(days=30), currency="USD", incoterm="FOB",
            )
            QuotationLine.objects.create(
                company=company, created_by=admin_user, quotation=qt, product=p1,
                sku_snapshot=p1.sku, name_snapshot=p1.name, hs_code_snapshot=p1.hs_code,
                unit_snapshot=p1.unit, quantity=Decimal("1000"), unit_price=Decimal("6.40"),
            )
            recalculate_sales_doc(qt)

        # Sample LC, Shipment, Tender, Task, Automation rule
        LetterOfCredit.objects.get_or_create(
            company=company, number="LC-2027-ET-001",
            defaults={"direction": "export", "partner": buyer, "amount": Decimal("64000.00"), "currency": "USD", "latest_ship_date": today + timedelta(days=20), "expiry_date": today + timedelta(days=28), "status": "open"},
        )
        Shipment.objects.get_or_create(
            company=company, number="SHP-2027-00001",
            defaults={"direction": "export", "cnf_agent": cnf, "mode": "sea_fcl", "port_of_loading": "Djibouti", "port_of_discharge": "Hamburg", "transit_corridor": "Djibouti corridor", "etd": today + timedelta(days=10), "eta": today + timedelta(days=34), "status": "booked", "timeline": [{"status": "planned", "at": timezone.now().isoformat()}, {"status": "booked", "at": timezone.now().isoformat()}]},
        )
        Tender.objects.get_or_create(
            company=company, reference="TND-2027-04",
            defaults={"title": "Annual Specialty Coffee Supply Framework", "issuer": "European Hospitality Group", "buyer": buyer, "closing_at": timezone.now() + timedelta(days=14), "estimated_value": Decimal("180000.00"), "currency": "USD", "status": "preparing", "go_no_go": "go", "go_no_go_reason": "Strong margin and available Grade 1 stock"},
        )
        Task.objects.get_or_create(
            company=company, title="Verify EUDR plot coordinates for Coffee Lot",
            defaults={"owner": admin_user, "due_date": today + timedelta(days=5), "object_type": "shipment"},
        )
        AutomationRule.objects.get_or_create(
            company=company, name="Draft Sales Order Checklist on Approval",
            defaults={"trigger_event": "salesorder.approved", "action_type": "create_tasks", "is_enabled": True, "requires_human_approval": True},
        )

        # Platform Super Admin, Subscription Plans, and Sample Pending Registration
        super_user, su_created = User.objects.get_or_create(
            email="superadmin@tdocs.local",
            defaults={"name": "Platform Super Admin", "is_staff": True, "is_superuser": True, "is_active": True},
        )
        if su_created:
            super_user.set_password("ChangeMe!2027")
            super_user.save()
        Membership.objects.get_or_create(
            user=super_user,
            defaults={"company": company, "role": RoleChoices.COMPANY_ADMIN, "is_active": True},
        )

        basic_plan, _ = SubscriptionPlan.objects.get_or_create(
            code="basic",
            defaults={
                "name": "Basic",
                "description": "Starter plan for single-branch traders",
                "max_employees": 5,
                "max_branches": 1,
                "features": {"import": True, "export": True, "logistics": True, "reporting": True, "integrations": False},
                "sort_order": 1,
            },
        )
        pro_plan, _ = SubscriptionPlan.objects.get_or_create(
            code="professional",
            defaults={
                "name": "Professional",
                "description": "Multi-branch import/export & logistics",
                "max_employees": 25,
                "max_branches": 5,
                "features": {"import": True, "export": True, "logistics": True, "reporting": True, "integrations": True},
                "sort_order": 2,
            },
        )
        SubscriptionPlan.objects.get_or_create(
            code="enterprise",
            defaults={
                "name": "Enterprise",
                "description": "Unlimited branches, employees, and custom integrations",
                "max_employees": None,
                "max_branches": None,
                "features": {"import": True, "export": True, "logistics": True, "reporting": True, "integrations": True},
                "sort_order": 3,
            },
        )
        CompanySubscription.objects.get_or_create(
            company=company,
            defaults={"plan": pro_plan, "status": CompanySubscription.Status.ACTIVE, "starts_at": today},
        )
        if not CompanyRegistration.objects.exists():
            CompanyRegistration.objects.create(
                company_name="Ethio Spice Exports PLC",
                registration_no="REG-ET-2027-091",
                tin="0099112233",
                trade_licence_no="TL-AA-2027-1190",
                country="ET",
                base_currency="ETB",
                address="Merkato, Addis Ababa, Ethiopia",
                company_email="contact@ethiospice.example",
                company_phone="+251115550199",
                admin_name="Dawit Bekele",
                admin_email="dawit@ethiospice.example",
                requested_plan=basic_plan,
                status=CompanyRegistration.Status.PENDING,
            )

        self.stdout.write(self.style.SUCCESS("Demo data seeded. Admin: admin@tdocs.local / ChangeMe!2027"))
