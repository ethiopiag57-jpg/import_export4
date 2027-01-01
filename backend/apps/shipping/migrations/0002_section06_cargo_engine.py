# Hand-written Django migration for Section 06 (shipping)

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
        ("shipping", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="ContainerSpec",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("version", models.PositiveIntegerField(default=1)),
                ("code", models.CharField(max_length=32)),
                ("name", models.CharField(max_length=120)),
                ("internal_length_cm", models.DecimalField(decimal_places=2, max_digits=10, validators=[django.core.validators.MinValueValidator(0)])),
                ("internal_width_cm", models.DecimalField(decimal_places=2, max_digits=10, validators=[django.core.validators.MinValueValidator(0)])),
                ("internal_height_cm", models.DecimalField(decimal_places=2, max_digits=10, validators=[django.core.validators.MinValueValidator(0)])),
                ("door_width_cm", models.DecimalField(decimal_places=2, default=Decimal("0"), max_digits=10, validators=[django.core.validators.MinValueValidator(0)])),
                ("door_height_cm", models.DecimalField(decimal_places=2, default=Decimal("0"), max_digits=10, validators=[django.core.validators.MinValueValidator(0)])),
                ("max_payload_kg", models.DecimalField(decimal_places=2, max_digits=14, validators=[django.core.validators.MinValueValidator(Decimal("0.01"))])),
                ("tare_weight_kg", models.DecimalField(decimal_places=2, default=Decimal("0"), max_digits=14, validators=[django.core.validators.MinValueValidator(0)])),
                ("max_gross_weight_kg", models.DecimalField(decimal_places=2, default=Decimal("0"), max_digits=14, validators=[django.core.validators.MinValueValidator(0)])),
                ("nominal_cbm", models.DecimalField(decimal_places=4, max_digits=10, validators=[django.core.validators.MinValueValidator(Decimal("0.0001"))])),
                ("usable_cbm", models.DecimalField(decimal_places=4, max_digits=10, validators=[django.core.validators.MinValueValidator(Decimal("0.0001"))])),
                ("carrier", models.CharField(blank=True, max_length=120)),
                ("equipment_spec", models.TextField(blank=True)),
                ("is_active", models.BooleanField(default=True)),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_set", to="accounts.company")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_created", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["nominal_cbm", "code"]},
        ),
        migrations.AddConstraint(
            model_name="containerspec",
            constraint=models.UniqueConstraint(fields=("company", "code"), name="uniq_container_spec_company_code"),
        ),
        migrations.CreateModel(
            name="CargoPackage",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("version", models.PositiveIntegerField(default=1)),
                ("package_code", models.CharField(db_index=True, max_length=60)),
                ("package_type", models.CharField(default="carton", max_length=60)),
                ("description", models.CharField(blank=True, max_length=255)),
                ("quantity", models.PositiveIntegerField(default=1, validators=[django.core.validators.MinValueValidator(1)])),
                ("length", models.DecimalField(decimal_places=4, max_digits=12, validators=[django.core.validators.MinValueValidator(Decimal("0.0001"))])),
                ("width", models.DecimalField(decimal_places=4, max_digits=12, validators=[django.core.validators.MinValueValidator(Decimal("0.0001"))])),
                ("height", models.DecimalField(decimal_places=4, max_digits=12, validators=[django.core.validators.MinValueValidator(Decimal("0.0001"))])),
                ("dimension_unit", models.CharField(choices=[("cm", "cm"), ("m", "m"), ("mm", "mm"), ("in", "in")], default="cm", max_length=5)),
                ("net_weight", models.DecimalField(decimal_places=4, default=Decimal("0"), max_digits=14, validators=[django.core.validators.MinValueValidator(0)])),
                ("gross_weight", models.DecimalField(decimal_places=4, default=Decimal("0"), max_digits=14, validators=[django.core.validators.MinValueValidator(0)])),
                ("weight_unit", models.CharField(choices=[("kg", "kg"), ("lb", "lb"), ("t", "tonne")], default="kg", max_length=5)),
                ("stackable", models.BooleanField(default=True)),
                ("rotatable", models.BooleanField(default=True)),
                ("fragile", models.BooleanField(default=False)),
                ("special_handling", models.CharField(blank=True, max_length=255)),
                ("hazardous_class", models.CharField(blank=True, max_length=60)),
                ("calculated_cbm", models.DecimalField(decimal_places=6, default=Decimal("0"), max_digits=14)),
                ("total_net_kg", models.DecimalField(decimal_places=4, default=Decimal("0"), max_digits=14)),
                ("total_gross_kg", models.DecimalField(decimal_places=4, default=Decimal("0"), max_digits=14)),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_set", to="accounts.company")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_created", to=settings.AUTH_USER_MODEL)),
                ("product", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="cargo_packages", to="catalog.product")),
                ("shipment", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="cargo_packages", to="shipping.shipment")),
            ],
            options={"ordering": ["-created_at"]},
        ),
    ]
