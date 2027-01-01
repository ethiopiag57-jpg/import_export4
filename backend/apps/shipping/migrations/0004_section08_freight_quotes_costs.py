# Hand-written Django migration for Section 08 (shipping)

import uuid
from decimal import Decimal
import django.core.validators
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0001_initial"),
        ("partners", "0001_initial"),
        ("shipping", "0003_section07_logistics_multimodal"),
    ]

    operations = [
        migrations.AddField(model_name="shipmentcharge", name="approved_budget", field=models.DecimalField(decimal_places=2, default=Decimal("0.00"), max_digits=18)),
        migrations.AddField(model_name="shipmentcharge", name="invoice_date", field=models.DateField(blank=True, null=True)),
        migrations.AddField(model_name="shipmentcharge", name="invoice_reference", field=models.CharField(blank=True, max_length=120)),
        migrations.AddField(model_name="shipmentcharge", name="payment_status", field=models.CharField(choices=[("unpaid", "Unpaid"), ("partial", "Partial"), ("paid", "Paid")], default="unpaid", max_length=20)),
        migrations.AddField(model_name="shipmentcharge", name="provider", field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="shipment_charges", to="partners.partner")),
        migrations.AddField(model_name="shipmentcharge", name="quoted_amount", field=models.DecimalField(decimal_places=2, default=Decimal("0.00"), max_digits=18)),
        migrations.AddField(model_name="shipmentcharge", name="transport_leg", field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="charges", to="shipping.shipmentleg")),
        migrations.CreateModel(
            name="FreightRFQ",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("version", models.PositiveIntegerField(default=1)),
                ("number", models.CharField(db_index=True, max_length=40)),
                ("mode", models.CharField(choices=[("sea_fcl", "Sea FCL"), ("sea_lcl", "Sea LCL"), ("air", "Air"), ("rail", "Railway"), ("road", "Road"), ("multimodal", "Multimodal")], default="sea_fcl", max_length=20)),
                ("origin", models.CharField(max_length=255)),
                ("destination", models.CharField(max_length=255)),
                ("cargo_weight_kg", models.DecimalField(decimal_places=4, default=Decimal("0"), max_digits=14, validators=[django.core.validators.MinValueValidator(0)])),
                ("cargo_cbm", models.DecimalField(decimal_places=6, default=Decimal("0"), max_digits=14, validators=[django.core.validators.MinValueValidator(0)])),
                ("package_count", models.PositiveIntegerField(default=0)),
                ("container_type", models.CharField(blank=True, max_length=40)),
                ("required_equipment", models.CharField(blank=True, max_length=120)),
                ("expected_ship_date", models.DateField(blank=True, null=True)),
                ("required_arrival_date", models.DateField(blank=True, null=True)),
                ("handling_notes", models.TextField(blank=True)),
                ("special_instructions", models.TextField(blank=True)),
                ("status", models.CharField(choices=[("draft", "Draft"), ("issued", "Issued"), ("closed", "Closed")], db_index=True, default="draft", max_length=20)),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_set", to="accounts.company")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_created", to=settings.AUTH_USER_MODEL)),
                ("providers", models.ManyToManyField(blank=True, related_name="freight_rfqs", to="partners.partner")),
                ("shipment", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="freight_rfqs", to="shipping.shipment")),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.AddConstraint(
            model_name="freightrfq",
            constraint=models.UniqueConstraint(fields=("company", "number"), name="uniq_freight_rfq_company_number"),
        ),
        migrations.CreateModel(
            name="FreightQuotation",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("version", models.PositiveIntegerField(default=1)),
                ("base_freight", models.DecimalField(decimal_places=2, default=Decimal("0.00"), max_digits=18, validators=[django.core.validators.MinValueValidator(0)])),
                ("handling_charges", models.DecimalField(decimal_places=2, default=Decimal("0.00"), max_digits=18, validators=[django.core.validators.MinValueValidator(0)])),
                ("documentation_charges", models.DecimalField(decimal_places=2, default=Decimal("0.00"), max_digits=18, validators=[django.core.validators.MinValueValidator(0)])),
                ("fuel_surcharge", models.DecimalField(decimal_places=2, default=Decimal("0.00"), max_digits=18, validators=[django.core.validators.MinValueValidator(0)])),
                ("terminal_charges", models.DecimalField(decimal_places=2, default=Decimal("0.00"), max_digits=18, validators=[django.core.validators.MinValueValidator(0)])),
                ("total_amount", models.DecimalField(decimal_places=2, default=Decimal("0.00"), max_digits=18)),
                ("currency", models.CharField(default="USD", max_length=3)),
                ("exchange_rate", models.DecimalField(decimal_places=6, default=Decimal("1.000000"), max_digits=18)),
                ("transit_days", models.PositiveIntegerField(default=0)),
                ("route", models.CharField(blank=True, max_length=255)),
                ("etd", models.DateField(blank=True, null=True)),
                ("eta", models.DateField(blank=True, null=True)),
                ("free_days", models.PositiveIntegerField(default=7)),
                ("included_services", models.TextField(blank=True)),
                ("excluded_services", models.TextField(blank=True)),
                ("payment_terms", models.CharField(blank=True, max_length=255)),
                ("valid_until", models.DateField(blank=True, null=True)),
                ("selected", models.BooleanField(default=False)),
                ("selection_reason", models.TextField(blank=True)),
                ("selected_at", models.DateTimeField(blank=True, null=True)),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_set", to="accounts.company")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_created", to=settings.AUTH_USER_MODEL)),
                ("provider", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="freight_quotations", to="partners.partner")),
                ("rfq", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="quotations", to="shipping.freightrfq")),
                ("selected_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="selected_freight_quotes", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["total_amount", "-created_at"]},
        ),
    ]
