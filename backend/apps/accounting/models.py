from decimal import Decimal
from django.core.exceptions import PermissionDenied
from django.core.validators import MinValueValidator
from django.db import models

from apps.core.models import CompanyScopedModel


class Account(CompanyScopedModel):
    class AccountType(models.TextChoices):
        ASSET = "asset", "Asset"
        LIABILITY = "liability", "Liability"
        EQUITY = "equity", "Equity"
        INCOME = "income", "Income"
        COST_OF_SALES = "cost_of_sales", "Cost of Sales"
        EXPENSE = "expense", "Expense"

    code = models.CharField(max_length=20, db_index=True)
    name = models.CharField(max_length=255)
    account_type = models.CharField(max_length=20, choices=AccountType.choices, db_index=True)
    parent = models.ForeignKey("self", on_delete=models.PROTECT, null=True, blank=True, related_name="children")
    currency = models.CharField(max_length=3, default="ETB")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]
        constraints = [
            models.UniqueConstraint(fields=["company", "code"], name="uniq_account_company_code"),
        ]

    def __str__(self):
        return f"{self.code} {self.name}"


class FiscalPeriod(CompanyScopedModel):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        CLOSED = "closed", "Closed"

    name = models.CharField(max_length=80)
    start_date = models.DateField(db_index=True)
    end_date = models.DateField(db_index=True)
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.OPEN)
    closed_by = models.ForeignKey("accounts.User", on_delete=models.PROTECT, null=True, blank=True, related_name="closed_periods")
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-start_date"]

    @property
    def is_closed(self):
        return self.status == self.Status.CLOSED


class JournalEntry(CompanyScopedModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        POSTED = "posted", "Posted"
        REVERSED = "reversed", "Reversed"

    number = models.CharField(max_length=40, db_index=True)
    entry_date = models.DateField(db_index=True)
    period = models.ForeignKey(FiscalPeriod, on_delete=models.PROTECT, related_name="journal_entries")
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.DRAFT, db_index=True)
    memo = models.TextField(blank=True)
    source_type = models.CharField(max_length=60, blank=True)
    source_id = models.CharField(max_length=80, blank=True)
    source_event_key = models.CharField(max_length=255, null=True, blank=True, unique=True)
    reversed_by_entry = models.ForeignKey("self", on_delete=models.PROTECT, null=True, blank=True, related_name="reverses")
    posted_by = models.ForeignKey("accounts.User", on_delete=models.PROTECT, null=True, blank=True, related_name="posted_journals")
    posted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-entry_date", "-created_at"]
        permissions = [
            ("post_journalentry", "Can post journal entries"),
        ]

    def delete(self, *args, **kwargs):
        if self.status != self.Status.DRAFT:
            raise PermissionDenied("Posted journal entries cannot be deleted. Post a reversal instead.")
        super().delete(*args, **kwargs)


class JournalLine(CompanyScopedModel):
    entry = models.ForeignKey(JournalEntry, on_delete=models.CASCADE, related_name="lines")
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="journal_lines")
    description = models.CharField(max_length=255, blank=True)
    currency = models.CharField(max_length=3, default="ETB")
    exchange_rate = models.DecimalField(max_digits=18, decimal_places=6, default=Decimal("1.000000"))
    debit_local = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"), validators=[MinValueValidator(0)])
    credit_local = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"), validators=[MinValueValidator(0)])
    partner = models.ForeignKey("partners.Partner", on_delete=models.PROTECT, null=True, blank=True)
    shipment = models.ForeignKey("shipping.Shipment", on_delete=models.PROTECT, null=True, blank=True)
    cost_center = models.CharField(max_length=80, blank=True)

    class Meta:
        ordering = ["created_at"]


class PostingRule(CompanyScopedModel):
    event_type = models.CharField(max_length=80, db_index=True)
    debit_account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="posting_rules_debit")
    credit_account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="posting_rules_credit")
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)


class ExchangeRate(CompanyScopedModel):
    currency = models.CharField(max_length=3, db_index=True)
    rate_date = models.DateField(db_index=True)
    rate_to_base = models.DecimalField(max_digits=18, decimal_places=6, validators=[MinValueValidator(Decimal("0.000001"))])
    source = models.CharField(max_length=120, blank=True)

    class Meta:
        ordering = ["-rate_date"]
        constraints = [
            models.UniqueConstraint(fields=["company", "currency", "rate_date"], name="uniq_fx_rate_date"),
        ]


class BankStatementLine(CompanyScopedModel):
    bank_account = models.ForeignKey("partners.BankAccount", on_delete=models.PROTECT, related_name="statement_lines", null=True, blank=True)
    statement_date = models.DateField()
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    reference = models.CharField(max_length=120, blank=True)
    description = models.CharField(max_length=255, blank=True)
    matched_entry = models.ForeignKey(JournalEntry, on_delete=models.PROTECT, null=True, blank=True, related_name="matched_statements")
    reconciled = models.BooleanField(default=False)

    class Meta:
        ordering = ["-statement_date"]


class TaxCode(CompanyScopedModel):
    code = models.CharField(max_length=32)
    name = models.CharField(max_length=120)
    rate_pct = models.DecimalField(max_digits=6, decimal_places=2, validators=[MinValueValidator(0)])
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    source_document = models.CharField(max_length=255, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["company", "code", "start_date"], name="uniq_tax_code_date"),
        ]


class Budget(CompanyScopedModel):
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="budgets")
    period = models.ForeignKey(FiscalPeriod, on_delete=models.PROTECT, related_name="budgets")
    cost_center = models.CharField(max_length=80, blank=True)
    amount = models.DecimalField(max_digits=18, decimal_places=2, validators=[MinValueValidator(0)])

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["company", "account", "period", "cost_center"], name="uniq_budget_acct_period_cc"),
        ]
