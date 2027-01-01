from decimal import Decimal
from django.db import transaction
from django.utils import timezone

from apps.audit.services import emit_event, log_action
from apps.core.exceptions import BusinessRuleError
from apps.core.models import DocumentStatus, amount_in_words, round_money
from apps.documents.services import next_number
from .models import Proforma, ProformaLine, Quotation, QuotationLine, SalesOrder, SalesOrderLine


def snapshot_buyer(buyer):
    addr = buyer.addresses.filter(is_primary=True).first() or buyer.addresses.first()
    return buyer.name, (addr.address_text if addr else "")


def recalculate_sales_doc(doc):
    subtotal = Decimal("0.00")
    for line in doc.lines.all():
        line_amt = round_money(line.quantity * line.unit_price)
        if line.line_amount != line_amt:
            line.line_amount = line_amt
            line.save(update_fields=["line_amount"])
        subtotal += line_amt
    doc.subtotal = round_money(subtotal)
    doc.grand_total = round_money(
        doc.subtotal - doc.discount + doc.freight + doc.insurance + doc.other_charges
    )
    doc.amount_in_words = amount_in_words(doc.grand_total, doc.currency)
    doc.save(update_fields=["subtotal", "grand_total", "amount_in_words"])
    return doc


@transaction.atomic
def convert_quotation_to_proforma(quotation: Quotation, user):
    if quotation.status not in {DocumentStatus.APPROVED, DocumentStatus.ISSUED}:
        raise BusinessRuleError("Only an approved or issued quotation can be converted to a proforma invoice.")
    buyer_name, buyer_addr = quotation.buyer_name_snapshot, quotation.buyer_address_snapshot
    pi = Proforma.objects.create(
        company=quotation.company,
        created_by=user,
        number=next_number(quotation.company, "PI", timezone.now().year),
        revision=1,
        status=DocumentStatus.DRAFT,
        quotation=quotation,
        buyer=quotation.buyer,
        buyer_name_snapshot=buyer_name,
        buyer_address_snapshot=buyer_addr,
        date=timezone.now().date(),
        currency=quotation.currency,
        exchange_rate=quotation.exchange_rate,
        incoterm=quotation.incoterm,
        discount=quotation.discount,
        freight=quotation.freight,
        insurance=quotation.insurance,
        other_charges=quotation.other_charges,
        notes=quotation.notes,
    )
    for ql in quotation.lines.all():
        ProformaLine.objects.create(
            company=quotation.company,
            created_by=user,
            proforma=pi,
            product=ql.product,
            sku_snapshot=ql.sku_snapshot,
            name_snapshot=ql.name_snapshot,
            hs_code_snapshot=ql.hs_code_snapshot,
            unit_snapshot=ql.unit_snapshot,
            quantity=ql.quantity,
            unit_price=ql.unit_price,
            line_amount=ql.line_amount,
        )
    recalculate_sales_doc(pi)
    log_action(quotation.company, user, "quotation.converted", "quotation", quotation.id, after={"proforma_id": str(pi.id), "proforma_number": pi.number})
    emit_event(quotation.company, "proforma.created", f"proforma.created:{pi.id}", {"proforma_id": str(pi.id), "quotation_id": str(quotation.id)})
    return pi


@transaction.atomic
def convert_proforma_to_sales_order(proforma: Proforma, user):
    if proforma.status not in {DocumentStatus.APPROVED, DocumentStatus.ISSUED}:
        raise BusinessRuleError("Only an approved or issued proforma invoice can be converted to a sales order.")
    so = SalesOrder.objects.create(
        company=proforma.company,
        created_by=user,
        number=next_number(proforma.company, "SO", timezone.now().year),
        revision=1,
        status=DocumentStatus.DRAFT,
        proforma=proforma,
        buyer=proforma.buyer,
        buyer_name_snapshot=proforma.buyer_name_snapshot,
        buyer_address_snapshot=proforma.buyer_address_snapshot,
        date=timezone.now().date(),
        currency=proforma.currency,
        exchange_rate=proforma.exchange_rate,
        incoterm=proforma.incoterm,
        port_of_loading=proforma.port_of_loading,
        port_of_discharge=proforma.port_of_discharge,
        delivery_date=proforma.delivery_date,
        payment_terms=proforma.payment_terms,
        discount=proforma.discount,
        freight=proforma.freight,
        insurance=proforma.insurance,
        other_charges=proforma.other_charges,
        notes=proforma.notes,
    )
    for pl in proforma.lines.all():
        SalesOrderLine.objects.create(
            company=proforma.company,
            created_by=user,
            sales_order=so,
            product=pl.product,
            sku_snapshot=pl.sku_snapshot,
            name_snapshot=pl.name_snapshot,
            hs_code_snapshot=pl.hs_code_snapshot,
            unit_snapshot=pl.unit_snapshot,
            quantity=pl.quantity,
            unit_price=pl.unit_price,
            line_amount=pl.line_amount,
        )
    recalculate_sales_doc(so)
    log_action(proforma.company, user, "proforma.converted", "proforma", proforma.id, after={"sales_order_id": str(so.id), "so_number": so.number})
    emit_event(proforma.company, "sales_order.created", f"sales_order.created:{so.id}", {"sales_order_id": str(so.id)})
    return so


@transaction.atomic
def revise_sales_doc(doc, user):
    model = doc.__class__
    if doc.status not in {DocumentStatus.APPROVED, DocumentStatus.ISSUED}:
        raise BusinessRuleError("Only approved or issued documents can be revised.")
    max_rev = model.objects.filter(company=doc.company, number=doc.number).order_by("-revision").values_list("revision", flat=True).first() or doc.revision
    doc.status = DocumentStatus.REVISED
    doc.save(update_fields=["status"])

    kwargs = {
        "company": doc.company,
        "created_by": user,
        "number": doc.number,
        "revision": max_rev + 1,
        "status": DocumentStatus.DRAFT,
        "buyer": doc.buyer,
        "buyer_name_snapshot": doc.buyer_name_snapshot,
        "buyer_address_snapshot": doc.buyer_address_snapshot,
        "date": timezone.now().date(),
        "currency": doc.currency,
        "exchange_rate": doc.exchange_rate,
        "incoterm": doc.incoterm,
        "discount": doc.discount,
        "freight": doc.freight,
        "insurance": doc.insurance,
        "other_charges": doc.other_charges,
        "notes": doc.notes,
        "parent": doc,
    }
    if model is Proforma:
        kwargs.update({
            "quotation": doc.quotation,
            "port_of_loading": doc.port_of_loading,
            "port_of_discharge": doc.port_of_discharge,
            "shipping_method": doc.shipping_method,
            "delivery_date": doc.delivery_date,
            "payment_terms": doc.payment_terms,
            "bank": doc.bank,
        })
        line_model, fk_name = ProformaLine, "proforma"
    else:
        line_model, fk_name = QuotationLine, "quotation"

    new_doc = model.objects.create(**kwargs)
    for line in doc.lines.all():
        line_model.objects.create(
            company=doc.company,
            created_by=user,
            **{fk_name: new_doc},
            product=line.product,
            sku_snapshot=line.sku_snapshot,
            name_snapshot=line.name_snapshot,
            hs_code_snapshot=line.hs_code_snapshot,
            unit_snapshot=line.unit_snapshot,
            quantity=line.quantity,
            unit_price=line.unit_price,
            line_amount=line.line_amount,
        )
    recalculate_sales_doc(new_doc)
    log_action(doc.company, user, f"{model.__name__.lower()}.revised", model.__name__.lower(), new_doc.id, after={"number": new_doc.number, "revision": new_doc.revision})
    return new_doc
