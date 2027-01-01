# Hand-written Django migration for Section 09 (inventory)

import uuid
from decimal import Decimal
import django.core.validators
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0002_section01_platform_multi_company"),
        ("inventory", "0001_initial"),
    ]

    operations = [
        migrations.AddField(model_name="warehouse", name="branch", field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="linked_warehouses", to="accounts.companybranch")),
        migrations.AddField(model_name="warehouse", name="capacity_cbm", field=models.DecimalField(decimal_places=2, default=Decimal("0"), max_digits=14, validators=[django.core.validators.MinValueValidator(0)])),
        migrations.AddField(model_name="warehouse", name="manager", field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="managed_warehouses", to=settings.AUTH_USER_MODEL)),
        migrations.AddField(model_name="warehouse", name="phone", field=models.CharField(blank=True, max_length=64)),
        migrations.CreateModel(
            name="WarehouseLocation",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("version", models.PositiveIntegerField(default=1)),
                ("code", models.CharField(max_length=40)),
                ("name", models.CharField(max_length=120)),
                ("location_type", models.CharField(choices=[("zone", "Zone"), ("rack", "Rack"), ("shelf", "Shelf"), ("bin", "Bin"), ("dispatch", "Dispatch Area"), ("quarantine", "Damaged / Quarantine")], default="zone", max_length=20)),
                ("capacity_cbm", models.DecimalField(decimal_places=2, default=Decimal("0"), max_digits=12, validators=[django.core.validators.MinValueValidator(0)])),
                ("is_active", models.BooleanField(default=True)),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_set", to="accounts.company")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_created", to=settings.AUTH_USER_MODEL)),
                ("parent", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="children", to="inventory.warehouselocation")),
                ("warehouse", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="locations", to="inventory.warehouse")),
            ],
            options={"ordering": ["warehouse", "code"]},
        ),
        migrations.AddConstraint(
            model_name="warehouselocation",
            constraint=models.UniqueConstraint(fields=("warehouse", "code"), name="uniq_wh_location_code"),
        ),
    ]
