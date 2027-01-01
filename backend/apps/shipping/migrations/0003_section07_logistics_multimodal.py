# Hand-written Django migration for Section 07 (shipping)

import uuid
from decimal import Decimal
import django.core.validators
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0001_initial"),
        ("shipping", "0002_section06_cargo_engine"),
    ]

    operations = [
        migrations.AlterField(
            model_name="shipment",
            name="mode",
            field=models.CharField(
                choices=[
                    ("sea_fcl", "Sea FCL"),
                    ("sea_lcl", "Sea LCL"),
                    ("air", "Air"),
                    ("rail", "Railway"),
                    ("road", "Road"),
                    ("multimodal", "Multimodal"),
                ],
                default="sea_fcl",
                max_length=20,
            ),
        ),
        migrations.CreateModel(
            name="WagonSpec",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("version", models.PositiveIntegerField(default=1)),
                ("code", models.CharField(max_length=32)),
                ("name", models.CharField(max_length=120)),
                ("operator", models.CharField(blank=True, help_text="e.g. Ethio-Djibouti Railway", max_length=120)),
                ("payload_kg", models.DecimalField(decimal_places=2, max_digits=14, validators=[django.core.validators.MinValueValidator(Decimal("0.01"))])),
                ("usable_cbm", models.DecimalField(decimal_places=4, max_digits=10, validators=[django.core.validators.MinValueValidator(Decimal("0.0001"))])),
                ("internal_length_cm", models.DecimalField(decimal_places=2, default=Decimal("0"), max_digits=10)),
                ("internal_width_cm", models.DecimalField(decimal_places=2, default=Decimal("0"), max_digits=10)),
                ("internal_height_cm", models.DecimalField(decimal_places=2, default=Decimal("0"), max_digits=10)),
                ("cargo_restrictions", models.TextField(blank=True)),
                ("is_available", models.BooleanField(default=True)),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_set", to="accounts.company")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_created", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["code"]},
        ),
        migrations.AddConstraint(
            model_name="wagonspec",
            constraint=models.UniqueConstraint(fields=("company", "code"), name="uniq_wagon_company_code"),
        ),
        migrations.CreateModel(
            name="Vehicle",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("version", models.PositiveIntegerField(default=1)),
                ("registration_no", models.CharField(max_length=40)),
                ("vehicle_type", models.CharField(choices=[("light_truck", "Light Truck"), ("medium_truck", "Medium Truck"), ("heavy_truck", "Heavy Truck"), ("flatbed", "Flatbed"), ("container_trailer", "Container Trailer"), ("refrigerated", "Refrigerated Truck"), ("tanker", "Tanker"), ("special", "Special Cargo Vehicle")], default="heavy_truck", max_length=30)),
                ("driver_name", models.CharField(blank=True, max_length=120)),
                ("driver_phone", models.CharField(blank=True, max_length=64)),
                ("payload_kg", models.DecimalField(decimal_places=2, default=Decimal("0"), max_digits=14, validators=[django.core.validators.MinValueValidator(0)])),
                ("capacity_cbm", models.DecimalField(decimal_places=4, default=Decimal("0"), max_digits=10, validators=[django.core.validators.MinValueValidator(0)])),
                ("dimensions", models.CharField(blank=True, max_length=120)),
                ("insurance_expiry", models.DateField(blank=True, null=True)),
                ("inspection_expiry", models.DateField(blank=True, null=True)),
                ("is_available", models.BooleanField(default=True)),
                ("current_location", models.CharField(blank=True, max_length=255)),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_set", to="accounts.company")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_created", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["registration_no"]},
        ),
        migrations.AddConstraint(
            model_name="vehicle",
            constraint=models.UniqueConstraint(fields=("company", "registration_no"), name="uniq_vehicle_company_reg"),
        ),
        migrations.CreateModel(
            name="ShipmentLeg",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("version", models.PositiveIntegerField(default=1)),
                ("sequence", models.PositiveIntegerField(default=1)),
                ("mode", models.CharField(choices=[("road", "Road"), ("sea_fcl", "Sea FCL"), ("sea_lcl", "Sea LCL"), ("air", "Air"), ("rail", "Railway")], max_length=20)),
                ("provider", models.CharField(blank=True, max_length=255)),
                ("origin", models.CharField(max_length=255)),
                ("destination", models.CharField(max_length=255)),
                ("booking_reference", models.CharField(blank=True, max_length=120)),
                ("reference_no", models.CharField(blank=True, help_text="Vessel/flight/train/truck ref", max_length=120)),
                ("scheduled_departure", models.DateField(blank=True, null=True)),
                ("scheduled_arrival", models.DateField(blank=True, null=True)),
                ("actual_departure", models.DateField(blank=True, null=True)),
                ("actual_arrival", models.DateField(blank=True, null=True)),
                ("cost", models.DecimalField(decimal_places=2, default=Decimal("0.00"), max_digits=18, validators=[django.core.validators.MinValueValidator(0)])),
                ("currency", models.CharField(default="USD", max_length=3)),
                ("status", models.CharField(choices=[("planned", "Planned"), ("booked", "Booked"), ("in_transit", "In Transit"), ("arrived", "Arrived"), ("completed", "Completed"), ("cancelled", "Cancelled")], default="planned", max_length=20)),
                ("milestones", models.JSONField(blank=True, default=list)),
                ("notes", models.TextField(blank=True)),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_set", to="accounts.company")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_created", to=settings.AUTH_USER_MODEL)),
                ("shipment", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="legs", to="shipping.shipment")),
            ],
            options={"ordering": ["shipment", "sequence"]},
        ),
    ]
