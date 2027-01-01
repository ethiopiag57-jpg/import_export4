from decimal import Decimal
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.audit.services import emit_event, log_action
from apps.core.exceptions import BusinessRuleError
from apps.core.models import round_money
from apps.documents.services import next_number
from .models import Account, FiscalPeriod, JournalEntry, JournalLine

DEFAULT_COA_TEMPLATE = [
    ("1000", "Assets", Account.AccountType.ASSET),
    ("1100", "Cash and Local Bank", Account.AccountType.ASSET),
    ("1120", "FX Retention Account", Account.AccountType.ASSET),
    ("1200", "Accounts Receivable", Account.AccountType.ASSET),
    ("1250", "Incentive Receivable", Account.AccountType.ASSET),
    ("1300", "Inventory", Account.AccountType.ASSET),
    ("1350", "Goods in Transit", Account.AccountType.ASSET),
    ("1400", "LC Margin", Account.AccountType.ASSET),
    ("1450", "Bid Security Deposit", Account.AccountType.ASSET),
    ("1500", "Recoverable VAT / Tax Credit", Account.AccountType.ASSET),
    ("2000", "Liabilities", Account.AccountType.LIABILITY),
    ("2100", "Accounts Payable", Account.AccountType.LIABILITY),
    ("2200", "Customer Advances", Account.AccountType.LIABILITY),
    ("2300", "Bank Loans", Account.AccountType.LIABILITY),
    ("2400", "Tax Payable", Account.AccountType.LIABILITY),
    ("2500", "Accrued Charges", Account.AccountType.LIABILITY),
    ("3000", "Equity", Account.AccountType.EQUITY),
    ("3100", "Share Capital", Account.AccountType.EQUITY),
    ("3200", "Retained Earnings", Account.AccountType.EQUITY),
    ("4000", "Income", Account.AccountType.INCOME),
    ("4100", "Export Sales", Account.AccountType.INCOME),
    ("4200", "Local Sales", Account.AccountType.INCOME),
    ("4300", "Cash Incentive Income", Account.AccountType.INCOME),
    ("4400", "FX Gain", Account.AccountType.INCOME),
    ("5000", "Cost of Sales", Account.AccountType.COST_OF_SALES),
    ("5100", "Cost of Goods Sold", Account.AccountType.COST_OF_SALES),
    ("5200", "Packing and Freight", Account.AccountType.COST_OF_SALES),
    ("5300", "Clearing and Handling", Account.AccountType.COST_OF_SALES),
    ("6000", "Expenses", Account.AccountType.EXPENSE),
    ("6100", "Salaries and Wages", Account.AccountType.EXPENSE),
    ("6200", "Rent and Office", Account.AccountType.EXPENSE),
    ("6300", "Bank Charges", Account.AccountType.EXPENSE),
    ("6400", "Commission", Account.AccountType.EXPENSE),
    ("6500", "Demurrage and Delay Expense", Account.AccountType.EXPENSE),
    ("6600", "FX Loss", Account.AccountType.EXPENSE),
]


@transaction.atomic
def seed_default_coa(company, user):
    created = 0
    for code, name, acc_type in DEFAULT_COA_TEMPLATE:
        _, was_created = Account.objects.get_or_create(
            company=company,
            code=code,
            defaults={"name": name, "account_type": acc_type, "currency": company.base_currency, "created_by": user},
        )
        if was_created:
            created += 1
    return created


@transaction.atomic
def post_journal_entry(entry_id, company, user):
    entry = JournalEntry.objects.select_for_update().get(pk=entry_id, company=company)
    # Lock fiscal period row so posting and period closing cannot race (PDF Section 39.5)
    period = FiscalPeriod.objects.select_for_update().get(pk=entry.period_id, company=company)
    if entry.status != JournalEntry.Status.DRAFT:
        raise BusinessRuleError("Only draft journal entries can be posted.")
    if period.is_closed:
        raise BusinessRuleError("Cannot post into a closed fiscal period.")
    lines = list(entry.lines.all())
    if not lines:
        raise BusinessRuleError("Journal entry must have at least one line.")
    debit = sum((l.debit_local for l in lines), Decimal("0.00"))
    credit = sum((l.credit_local for l in lines), Decimal("0.00"))
    if debit != credit or debit <= 0:
        raise BusinessRuleError(f"Journal entry is not balanced (debit={debit}, credit={credit}).")
    entry.status = JournalEntry.Status.POSTED
    entry.posted_by = user
    entry.posted_at = timezone.now()
    entry.save(update_fields=["status", "posted_by", "posted_at"])
    log_action(company, user, "journal.posted", "journal_entry", entry.id, after={"number": entry.number, "total": str(debit)})
    emit_event(company, "journal.posted", f"journal.posted:{entry.id}", {"entry_id": str(entry.id)})
    return entry


@transaction.atomic
def reverse_journal_entry(entry_id, company, user, memo: str = ""):
    orig = JournalEntry.objects.select_for_update().get(pk=entry_id, company=company)
    if orig.status != JournalEntry.Status.POSTED:
        raise BusinessRuleError("Only posted journal entries can be reversed.")
    period = FiscalPeriod.objects.select_for_update().get(pk=orig.period_id, company=company)
    if period.is_closed:
        raise BusinessRuleError("Cannot reverse in a closed period; reopen or post in an open period.")
    rev = JournalEntry.objects.create(
        company=company,
        created_by=user,
        number=next_number(company, "JE", timezone.now().year),
        entry_date=timezone.now().date(),
        period=period,
        status=JournalEntry.Status.DRAFT,
        memo=memo or f"Reversal of {orig.number}",
        source_type="reversal",
        source_id=str(orig.id),
    )
    for line in orig.lines.all():
        JournalLine.objects.create(
            company=company,
            created_by=user,
            entry=rev,
            account=line.account,
            description=f"REV: {line.description}",
            currency=line.currency,
            exchange_rate=line.exchange_rate,
            debit_local=line.credit_local,
            credit_local=line.debit_local,
            partner=line.partner,
            shipment=line.shipment,
            cost_center=line.cost_center,
        )
    rev = post_journal_entry(rev.id, company, user)
    orig.status = JournalEntry.Status.REVERSED
    orig.reversed_by_entry = rev
    orig.save(update_fields=["status", "reversed_by_entry"])
    log_action(company, user, "journal.reversed", "journal_entry", orig.id, after={"reversal_number": rev.number})
    return rev


def build_trial_balance(company, period_id=None):
    qs = JournalLine.objects.filter(company=company, entry__status__in=[JournalEntry.Status.POSTED, JournalEntry.Status.REVERSED])
    if period_id:
        qs = qs.filter(entry__period_id=period_id)
    grouped = qs.values("account__id", "account__code", "account__name", "account__account_type").annotate(
        debit=Sum("debit_local"),
        credit=Sum("credit_local"),
    ).order_by("account__code")
    rows = []
    total_debit = Decimal("0.00")
    total_credit = Decimal("0.00")
    for g in grouped:
        d = round_money(g["debit"] or 0)
        c = round_money(g["credit"] or 0)
        total_debit += d
        total_credit += c
        rows.append({
            "account_id": str(g["account__id"]),
            "code": g["account__code"],
            "name": g["account__name"],
            "account_type": g["account__account_type"],
            "debit": str(d),
            "credit": str(c),
            "balance": str(round_money(d - c)),
        })
    return {
        "rows": rows,
        "total_debit": str(round_money(total_debit)),
        "total_credit": str(round_money(total_credit)),
        "balanced": total_debit == total_credit,
    }
