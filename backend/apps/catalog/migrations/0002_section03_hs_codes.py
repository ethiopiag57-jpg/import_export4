# Hand-written Django migration for Section 03 (catalog)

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
    ]

    operations = [
        migrations.AddField(model_name="product", name="certificates_notes", field=models.TextField(blank=True)),
        migrations.AddField(model_name="product", name="country_of_origin", field=models.CharField(blank=True, max_length=2)),
        migrations.AddField(model_name="product", name="moq", field=models.DecimalField(decimal_places=4, default=Decimal("1"), max_digits=14, validators=[django.core.validators.MinValueValidator(0)])),
        migrations.AddField(model_name="product", name="package_dimensions", field=models.CharField(blank=True, max_length=120)),
        migrations.CreateModel(
            name="HSCode",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("version", models.PositiveIntegerField(default=1)),
                ("code", models.CharField(db_index=True, max_length=20)),
                ("description", models.TextField()),
                ("chapter", models.CharField(blank=True, db_index=True, max_length=4)),
                ("heading", models.CharField(blank=True, max_length=6)),
                ("country_code", models.CharField(blank=True, default="ET", max_length=2)),
                ("tariff_notes", models.TextField(blank=True)),
                ("classification_notes", models.TextField(blank=True)),
                ("required_certificates", models.JSONField(blank=True, default=list)),
                ("permit_requirements", models.TextField(blank=True)),
                ("ai_suggested", models.BooleanField(default=False)),
                ("verified", models.BooleanField(default=False)),
                ("verified_at", models.DateTimeField(blank=True, null=True)),
                ("history", models.JSONField(blank=True, default=list)),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_set", to="accounts.company")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_created", to=settings.AUTH_USER_MODEL)),
                ("verified_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="verified_hs_codes", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["code"]},
        ),
        migrations.AddConstraint(
            model_name="hscode",
            constraint=models.UniqueConstraint(fields=("company", "code", "country_code"), name="uniq_hs_company_code_country"),
        ),
    ]
