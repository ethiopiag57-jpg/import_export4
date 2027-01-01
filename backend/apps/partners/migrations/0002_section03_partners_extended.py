# Hand-written Django migration for Section 03 (partners)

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
    ]

    operations = [
        migrations.AddField(model_name="partner", name="credit_limit", field=models.DecimalField(decimal_places=2, default=Decimal("0.00"), max_digits=18, validators=[django.core.validators.MinValueValidator(0)])),
        migrations.AddField(model_name="partner", name="delivery_terms", field=models.CharField(blank=True, max_length=120)),
        migrations.AddField(model_name="partner", name="payment_terms", field=models.CharField(blank=True, max_length=255)),
        migrations.AddField(model_name="partner", name="preferred_currency", field=models.CharField(default="USD", max_length=3)),
        migrations.AddField(model_name="partner", name="registration_no", field=models.CharField(blank=True, max_length=100)),
        migrations.AddField(model_name="partner", name="verification_status", field=models.CharField(choices=[("unverified", "Unverified"), ("verified", "Verified"), ("rejected", "Rejected")], default="unverified", max_length=20)),
        migrations.AddField(model_name="partner", name="verified_at", field=models.DateTimeField(blank=True, null=True)),
        migrations.AddField(model_name="partner", name="verified_by", field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="verified_partners", to=settings.AUTH_USER_MODEL)),
        migrations.CreateModel(
            name="PartnerDispute",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("version", models.PositiveIntegerField(default=1)),
                ("subject", models.CharField(max_length=255)),
                ("description", models.TextField()),
                ("severity", models.CharField(choices=[("low", "Low"), ("medium", "Medium"), ("high", "High")], default="medium", max_length=20)),
                ("status", models.CharField(choices=[("open", "Open"), ("in_review", "In Review"), ("resolved", "Resolved"), ("closed", "Closed")], default="open", max_length=20)),
                ("resolution_notes", models.TextField(blank=True)),
                ("resolved_at", models.DateTimeField(blank=True, null=True)),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_set", to="accounts.company")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_created", to=settings.AUTH_USER_MODEL)),
                ("partner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="disputes", to="partners.partner")),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="PartnerCommunication",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("version", models.PositiveIntegerField(default=1)),
                ("channel", models.CharField(choices=[("email", "Email"), ("phone", "Phone"), ("meeting", "Meeting"), ("note", "Note")], default="email", max_length=30)),
                ("subject", models.CharField(max_length=255)),
                ("summary", models.TextField()),
                ("communicated_at", models.DateTimeField()),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_set", to="accounts.company")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_created", to=settings.AUTH_USER_MODEL)),
                ("partner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="communications", to="partners.partner")),
            ],
            options={"ordering": ["-communicated_at"]},
        ),
    ]
