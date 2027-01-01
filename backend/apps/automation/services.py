from datetime import timedelta
from decimal import Decimal
from django.db import transaction
from django.utils import timezone

from apps.accounting.models import Account, FiscalPeriod, JournalEntry, JournalLine
from apps.audit.models import OutboxEvent
from apps.audit.services import log_action, notify_user
from apps.documents.services import next_number
from apps.finance.models import Payment
from apps.shipping.models import CommercialInvoice
from .models import AutomationRule, AutomationRun, Task


def _get_open_period(company, target_date):
    return (
        FiscalPeriod.objects.filter(
            company=company,
            status=FiscalPeriod.Status.OPEN,
            start_date__lte=target_date,
            end_date__gte=target_date,
        ).first()
        or FiscalPeriod.objects.filter(company=company, status=FiscalPeriod.Status.OPEN).order_by("-start_date").first()
    )


def _create_draft_sales_journal(company, invoice_id, user=None):
    inv = CommercialInvoice.objects.filter(company=company, pk=invoice_id).first()
    if not inv:
        return {"skipped": "invoice not found"}
    event_key = f"auto.je.invoice:{inv.id}"
    if JournalEntry.objects.filter(source_event_key=event_key).exists():
        return {"skipped": "already drafted"}
    period = _get_open_period(company, inv.invoice_date)
    ar = Account.objects.filter(company=company, code="1200").first()
    sales = Account.objects.filter(company=company, code="4100").first()
    if not period or not ar or not sales:
        return {"skipped": "missing open period or 1200/4100 accounts"}
    local_amt = (inv.grand_total * inv.exchange_rate).quantize(Decimal("0.01"))
    if local_amt <= 0:
        return {"skipped": "zero amount"}
    je = JournalEntry.objects.create(
        company=company,
        created_by=user,
        number=next_number(company, "JE", timezone.now().year),
        entry_date=inv.invoice_date,
        period=period,
        status=JournalEntry.Status.DRAFT,
        memo=f"Auto-draft: Export Sale {inv.number} ({inv.buyer_name_snapshot})",
        source_type="commercial_invoice",
        source_id=str(inv.id),
        source_event_key=event_key,
    )
    JournalLine.objects.create(
        company=company, created_by=user, entry=je, account=ar,
        description=f"Receivable {inv.number}", currency=inv.currency,
        exchange_rate=inv.exchange_rate, debit_local=local_amt, credit_local=Decimal("0.00"),
        partner=inv.buyer, shipment=inv.shipment,
    )
    JournalLine.objects.create(
        company=company, created_by=user, entry=je, account=sales,
        description=f"Export Sales {inv.number}", currency=inv.currency,
        exchange_rate=inv.exchange_rate, debit_local=Decimal("0.00"), credit_local=local_amt,
        partner=inv.buyer, shipment=inv.shipment,
    )
    return {"journal_number": je.number, "amount_local": str(local_amt)}


def _create_draft_payment_journal(company, payment_id, user=None):
    pay = Payment.objects.filter(company=company, pk=payment_id).first()
    if not pay:
        return {"skipped": "payment not found"}
    event_key = f"auto.je.payment:{pay.id}"
    if JournalEntry.objects.filter(source_event_key=event_key).exists():
        return {"skipped": "already drafted"}
    period = _get_open_period(company, pay.payment_date)
    bank = Account.objects.filter(company=company, code="1100").first()
    ar = Account.objects.filter(company=company, code="1200").first()
    if not period or not bank or not ar:
        return {"skipped": "missing open period or 1100/1200 accounts"}
    local_amt = (pay.amount * pay.exchange_rate).quantize(Decimal("0.01"))
    fx_diff = pay.realised_fx_gain_loss or Decimal("0.00")
    je = JournalEntry.objects.create(
        company=company,
        created_by=user,
        number=next_number(company, "JE", timezone.now().year),
        entry_date=pay.payment_date,
        period=period,
        status=JournalEntry.Status.DRAFT,
        memo=f"Auto-draft: Payment {pay.number} ({pay.partner.name})",
        source_type="payment",
        source_id=str(pay.id),
        source_event_key=event_key,
    )
    JournalLine.objects.create(
        company=company, created_by=user, entry=je, account=bank,
        description=f"Receipt {pay.number}", currency=pay.currency,
        exchange_rate=pay.exchange_rate, debit_local=local_amt, credit_local=Decimal("0.00"),
        partner=pay.partner,
    )
    ar_credit = (local_amt - fx_diff).quantize(Decimal("0.01"))
    JournalLine.objects.create(
        company=company, created_by=user, entry=je, account=ar,
        description=f"Settle AR {pay.number}", currency=pay.currency,
        exchange_rate=pay.exchange_rate, debit_local=Decimal("0.00"), credit_local=max(ar_credit, Decimal("0.00")),
        partner=pay.partner,
    )
    if fx_diff > 0:
        fx_gain = Account.objects.filter(company=company, code="4400").first()
        if fx_gain:
            JournalLine.objects.create(
                company=company, created_by=user, entry=je, account=fx_gain,
                description="Realised FX Gain", debit_local=Decimal("0.00"), credit_local=fx_diff,
            )
    elif fx_diff < 0:
        fx_loss = Account.objects.filter(company=company, code="6600").first()
        if fx_loss:
            JournalLine.objects.create(
                company=company, created_by=user, entry=je, account=fx_loss,
                description="Realised FX Loss", debit_local=abs(fx_diff), credit_local=Decimal("0.00"),
            )
    return {"journal_number": je.number, "amount_local": str(local_amt)}


def _create_order_checklist(company, order_id, user=None):
    today = timezone.now().date()
    titles = [
        ("Verify buyer sanctions screening", 1),
        ("Confirm LC / advance payment terms", 2),
        ("Plan shipment, container & C&F agent", 4),
        ("Prepare commercial invoice, packing list & origin certificate", 6),
    ]
    created = 0
    for title, offset in titles:
        _, was_created = Task.objects.get_or_create(
            company=company,
            object_type="sales_order",
            object_id=str(order_id),
            title=title,
            defaults={"created_by": user, "owner": user, "due_date": today + timedelta(days=offset)},
        )
        if was_created:
            created += 1
    return {"tasks_created": created}


@transaction.atomic
def process_outbox_events(company, user=None, limit: int = 50):
    """Idempotently process pending OutboxEvents for a company."""
    events = list(
        OutboxEvent.objects.select_for_update()
        .filter(company=company, status=OutboxEvent.Status.PENDING)
        .order_by("created_at")[:limit]
    )
    processed = 0
    for ev in events:
        try:
            rules = AutomationRule.objects.filter(company=company, trigger_event=ev.event_type, is_enabled=True)
            # Built-in default handlers so core trade automation works out-of-the-box
            output = {}
            if ev.event_type in {"sales_order.created", "salesorder.approved"}:
                oid = ev.payload.get("sales_order_id") or ev.payload.get("id")
                if oid:
                    output = _create_order_checklist(company, oid, user)
            elif ev.event_type == "invoice.issued":
                iid = ev.payload.get("invoice_id")
                if iid:
                    output = _create_draft_sales_journal(company, iid, user)
            elif ev.event_type == "payment.approved":
                pid = ev.payload.get("payment_id")
                if pid:
                    output = _create_draft_payment_journal(company, pid, user)

            for rule in rules:
                AutomationRun.objects.get_or_create(
                    rule=rule,
                    event_key=ev.event_key,
                    defaults={
                        "company": company,
                        "created_by": user,
                        "status": AutomationRun.Status.SUCCEEDED,
                        "output": output,
                    },
                )

            if user and output:
                notify_user(
                    company,
                    user,
                    title=f"Automation: {ev.event_type}",
                    message=f"Prepared {output}",
                    level="info",
                )

            ev.status = OutboxEvent.Status.PROCESSED
            ev.attempts += 1
            ev.processed_at = timezone.now()
            ev.save(update_fields=["status", "attempts", "processed_at"])
            processed += 1
        except Exception as exc:
            ev.status = OutboxEvent.Status.FAILED
            ev.attempts += 1
            ev.last_error = str(exc)
            ev.save(update_fields=["status", "attempts", "last_error"])

    if processed and user:
        log_action(company, user, "automation.outbox_processed", "outbox", "batch", after={"processed": processed})
    return {"processed": processed, "total_checked": len(events)}
