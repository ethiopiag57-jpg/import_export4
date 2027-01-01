# Hand-written Django migration for Section 03 (purchasing)

import uuid
from decimal import Decimal
import django.core.validators
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0002_section01_platform_multi_company"),
        ("catalog", "0001_initial"),
        ("partners", "0001_initial"),
        ("purchasing", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="PurchaseRequest",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("version", models.PositiveIntegerField(default=1)),
                ("number", models.CharField(db_index=True, max_length=40)),
                ("needed_by", models.DateField(blank=True, null=True)),
                ("status", models.CharField(choices=[("draft", "Draft"), ("submitted", "Submitted"), ("approved", "Approved"), ("issued", "Issued"), ("revised", "Revised"), ("closed", "Closed"), ("cancelled", "Cancelled")], db_index=True, default="draft", max_length=20)),
                ("justification", models.TextField(blank=True)),
                ("rejection_reason", models.TextField(blank=True)),
                ("approved_at", models.DateTimeField(blank=True, null=True)),
                ("approved_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="approved_prs", to=settings.AUTH_USER_MODEL)),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_set", to="accounts.company")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_created", to=settings.AUTH_USER_MODEL)),
                ("department", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="purchase_requests", to="accounts.department")),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.AddConstraint(
            model_name="purchaserequest",
            constraint=models.UniqueConstraint(fields=("company", "number"), name="uniq_pr_company_number"),
        ),
        migrations.CreateModel(
            name="PurchaseRequestLine",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("version", models.PositiveIntegerField(default=1)),
                ("sku_snapshot", models.CharField(max_length=80)),
                ("name_snapshot", models.CharField(max_length=255)),
                ("quantity", models.DecimalField(decimal_places=4, max_digits=18, validators=[django.core.validators.MinValueValidator(Decimal("0.0001"))])),
                ("estimated_unit_price", models.DecimalField(decimal_places=4, default=Decimal("0"), max_digits=18, validators=[django.core.validators.MinValueValidator(0)])),
                ("notes", models.CharField(blank=True, max_length=255)),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_set", to="accounts.company")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_created", to=settings.AUTH_USER_MODEL)),
                ("product", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="catalog.product")),
                ("purchase_request", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="lines", to="purchasing.purchaserequest")),
            ],
            options={"abstract": False},
        ),
        migrations.CreateModel(
            name="SupplierRFQ",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("version", models.PositiveIntegerField(default=1)),
                ("number", models.CharField(db_index=True, max_length=40)),
                ("issue_date", models.DateField()),
                ("closing_date", models.DateField(blank=True, null=True)),
                ("currency", models.CharField(default="USD", max_length=3)),
                ("incoterm", models.CharField(choices=[("EXW", "EXW - Ex Works"), ("FCA", "FCA - Free Carrier"), ("CPT", "CPT - Carriage Paid To"), ("CIP", "CIP - Carriage and Insurance Paid To"), ("DAP", "DAP - Delivered at Place"), ("DPU", "DPU - Delivered at Place Unloaded"), ("DDP", "DDP - Delivered Duty Paid"), ("FAS", "FAS - Free Alongside Ship"), ("FOB", "FOB - Free on Board"), ("CFR", "CFR - Cost and Freight"), ("CIF", "CIF - Cost, Insurance and Freight")], default="FOB", max_length=3)),
                ("status", models.CharField(choices=[("draft", "Draft"), ("issued", "Issued"), ("closed", "Closed")], db_index=True, default="draft", max_length=20)),
                ("notes", models.TextField(blank=True)),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_set", to="accounts.company")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_created", to=settings.AUTH_USER_MODEL)),
                ("purchase_request", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="rfqs", to="purchasing.purchaserequest")),
                ("suppliers", models.ManyToManyField(blank=True, related_name="rfqs", to="partners.partner")),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.AddConstraint(
            model_name="supplierrfq",
            constraint=models.UniqueConstraint(fields=("company", "number"), name="uniq_rfq_company_number"),
        ),
        migrations.CreateModel(
            name="SupplierRFQLine",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("version", models.PositiveIntegerField(default=1)),
                ("sku_snapshot", models.CharField(max_length=80)),
                ("name_snapshot", models.CharField(max_length=255)),
                ("quantity", models.DecimalField(decimal_places=4, max_digits=18, validators=[django.core.validators.MinValueValidator(Decimal("0.0001"))])),
                ("specs", models.CharField(blank=True, max_length=255)),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_set", to="accounts.company")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_created", to=settings.AUTH_USER_MODEL)),
                ("product", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="catalog.product")),
                ("rfq", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="lines", to="purchasing.supplierrfq")),
            ],
            options={"abstract": False},
        ),
        migrations.AddField(model_name="supplieroffer", name="rfq", field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="offers", to="purchasing.supplierrfq")),
        migrations.AddField(model_name="purchaseorder", name="delivery_destination", field=models.CharField(blank=True, max_length=255)),
        migrations.AddField(model_name="purchaseorder", name="parent", field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="revisions", to="purchasing.purchaseorder")),
    ]
