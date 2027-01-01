# Hand-written Django migration for Section 05 (sales)

import uuid
from decimal import Decimal
import django.core.validators
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0001_initial"),
        ("catalog", "0001_initial"),
        ("partners", "0001_initial"),
        ("sales", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="salesorder",
            name="fulfillment_status",
            field=models.CharField(
                choices=[
                    ("confirmed", "Sales Order Confirmed"),
                    ("stock_reserved", "Stock Reserved"),
                    ("preparation", "Production / Preparation"),
                    ("packing", "Packing"),
                    ("shipment_ready", "Shipment Ready"),
                    ("dispatched", "Dispatched"),
                    ("delivered", "Delivered"),
                    ("closed", "Closed"),
                ],
                db_index=True,
                default="confirmed",
                max_length=25,
            ),
        ),
        migrations.CreateModel(
            name="BuyerInquiry",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("version", models.PositiveIntegerField(default=1)),
                ("number", models.CharField(db_index=True, max_length=40)),
                ("country", models.CharField(blank=True, max_length=2)),
                ("quantity", models.DecimalField(decimal_places=4, max_digits=18, validators=[django.core.validators.MinValueValidator(Decimal("0.0001"))])),
                ("required_quality", models.CharField(blank=True, max_length=255)),
                ("packaging", models.CharField(blank=True, max_length=255)),
                ("target_price", models.DecimalField(decimal_places=4, default=Decimal("0"), max_digits=18, validators=[django.core.validators.MinValueValidator(0)])),
                ("currency", models.CharField(default="USD", max_length=3)),
                ("delivery_destination", models.CharField(blank=True, max_length=255)),
                ("required_delivery_date", models.DateField(blank=True, null=True)),
                ("payment_preference", models.CharField(blank=True, max_length=255)),
                ("status", models.CharField(choices=[("new", "New Inquiry"), ("quoted", "Quotation Prepared"), ("won", "Accepted / Won"), ("lost", "Lost")], db_index=True, default="new", max_length=20)),
                ("notes", models.TextField(blank=True)),
                ("buyer", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="buyer_inquiries", to="partners.partner")),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_set", to="accounts.company")),
                ("converted_quotation", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="source_inquiries", to="sales.quotation")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_created", to=settings.AUTH_USER_MODEL)),
                ("product", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="buyer_inquiries", to="catalog.product")),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.AddConstraint(
            model_name="buyerinquiry",
            constraint=models.UniqueConstraint(fields=("company", "number"), name="uniq_inquiry_company_number"),
        ),
    ]
