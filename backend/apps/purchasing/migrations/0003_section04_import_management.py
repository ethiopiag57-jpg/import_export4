# Hand-written Django migration for Section 04 (purchasing)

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
        ("inventory", "0001_initial"),
        ("partners", "0001_initial"),
        ("purchasing", "0002_section03_pr_rfq_po_rev"),
        ("shipping", "0001_initial"),
    ]

    operations = [
        migrations.AddField(model_name="goodsreceiptline", name="inspection_result", field=models.CharField(choices=[("pending", "Pending"), ("passed", "Passed"), ("partial", "Partial"), ("rejected", "Rejected")], default="pending", max_length=20)),
        migrations.AddField(model_name="goodsreceiptline", name="warehouse_location", field=models.CharField(blank=True, max_length=120)),
        migrations.CreateModel(
            name="ImportRequest",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("version", models.PositiveIntegerField(default=1)),
                ("number", models.CharField(db_index=True, max_length=40)),
                ("currency", models.CharField(default="USD", max_length=3)),
                ("total_value", models.DecimalField(decimal_places=2, default=Decimal("0.00"), max_digits=18)),
                ("estimated_cost", models.DecimalField(decimal_places=2, default=Decimal("0.00"), max_digits=18)),
                ("actual_cost", models.DecimalField(decimal_places=2, default=Decimal("0.00"), max_digits=18)),
                ("country_of_origin", models.CharField(blank=True, max_length=2)),
                ("country_of_supply", models.CharField(blank=True, max_length=2)),
                ("purpose", models.TextField(blank=True)),
                ("required_delivery_date", models.DateField(blank=True, null=True)),
                ("required_permits", models.TextField(blank=True)),
                ("supporting_docs", models.JSONField(blank=True, default=list)),
                ("status", models.CharField(choices=[("draft", "Draft"), ("submitted", "Pending Approval"), ("returned", "Returned for Correction"), ("approved", "Approved"), ("rejected", "Rejected"), ("po_issued", "Purchase Order Issued"), ("cargo_ready", "Cargo Ready"), ("booked", "Shipment Booked"), ("in_transit", "In Transit"), ("arrived", "Arrived"), ("customs_processing", "Customs Processing"), ("customs_released", "Customs Released"), ("warehouse_receipt", "Warehouse Receipt"), ("completed", "Completed")], db_index=True, default="draft", max_length=25)),
                ("approval_deadline", models.DateField(blank=True, null=True)),
                ("approval_history", models.JSONField(blank=True, default=list)),
                ("branch", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="import_requests", to="accounts.companybranch")),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_set", to="accounts.company")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_created", to=settings.AUTH_USER_MODEL)),
                ("department", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="import_requests", to="accounts.department")),
                ("destination_warehouse", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="import_requests", to="inventory.warehouse")),
                ("purchase_order", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="import_requests", to="purchasing.purchaseorder")),
                ("requester", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="import_requests", to=settings.AUTH_USER_MODEL)),
                ("shipment", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="import_requests", to="shipping.shipment")),
                ("supplier", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="import_requests", to="partners.partner")),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.AddConstraint(
            model_name="importrequest",
            constraint=models.UniqueConstraint(fields=("company", "number"), name="uniq_import_req_company_number"),
        ),
        migrations.CreateModel(
            name="ImportRequestLine",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("version", models.PositiveIntegerField(default=1)),
                ("sku_snapshot", models.CharField(max_length=80)),
                ("name_snapshot", models.CharField(max_length=255)),
                ("quantity", models.DecimalField(decimal_places=4, max_digits=18, validators=[django.core.validators.MinValueValidator(Decimal("0.0001"))])),
                ("unit_price", models.DecimalField(decimal_places=4, max_digits=18, validators=[django.core.validators.MinValueValidator(0)])),
                ("line_total", models.DecimalField(decimal_places=2, default=Decimal("0.00"), max_digits=18)),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_set", to="accounts.company")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_created", to=settings.AUTH_USER_MODEL)),
                ("import_request", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="lines", to="purchasing.importrequest")),
                ("product", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="catalog.product")),
            ],
            options={"abstract": False},
        ),
        migrations.CreateModel(
            name="CustomsClearance",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("version", models.PositiveIntegerField(default=1)),
                ("declaration_reference", models.CharField(db_index=True, max_length=120)),
                ("declaration_date", models.DateField()),
                ("customs_office", models.CharField(max_length=255)),
                ("declared_value", models.DecimalField(decimal_places=2, default=Decimal("0.00"), max_digits=18)),
                ("currency", models.CharField(default="USD", max_length=3)),
                ("assessment_amount", models.DecimalField(decimal_places=2, default=Decimal("0.00"), max_digits=18)),
                ("duties_and_taxes", models.DecimalField(decimal_places=2, default=Decimal("0.00"), max_digits=18)),
                ("inspection_status", models.CharField(choices=[("pending", "Pending"), ("passed", "Passed"), ("flagged", "Flagged"), ("released", "Released")], default="pending", max_length=20)),
                ("payment_reference", models.CharField(blank=True, max_length=120)),
                ("release_date", models.DateField(blank=True, null=True)),
                ("notes", models.TextField(blank=True)),
                ("clearance_agent", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="customs_clearances", to="partners.partner")),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_set", to="accounts.company")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_created", to=settings.AUTH_USER_MODEL)),
                ("import_request", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="customs_clearances", to="purchasing.importrequest")),
                ("shipment", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="customs_clearances", to="shipping.shipment")),
            ],
            options={"ordering": ["-declaration_date", "-created_at"]},
        ),
    ]
