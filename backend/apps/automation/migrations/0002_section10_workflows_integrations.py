# Hand-written Django migration for Section 10 (automation)

import uuid
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0002_section01_platform_multi_company"),
        ("automation", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="WorkflowDefinition",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("version", models.PositiveIntegerField(default=1)),
                ("name", models.CharField(max_length=120)),
                ("module", models.CharField(db_index=True, help_text="imports, exports, purchasing, sales, finance, shipping", max_length=40)),
                ("trigger_event", models.CharField(max_length=80)),
                ("stages", models.JSONField(default=list, help_text="Ordered list of {order, name, role, min_amount, deadline_hours, escalate_to}")),
                ("amount_threshold", models.DecimalField(blank=True, decimal_places=2, max_digits=18, null=True)),
                ("required_documents", models.JSONField(blank=True, default=list)),
                ("is_active", models.BooleanField(default=True)),
                ("branch", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="workflows", to="accounts.companybranch")),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_set", to="accounts.company")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_created", to=settings.AUTH_USER_MODEL)),
                ("department", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="workflows", to="accounts.department")),
            ],
            options={"ordering": ["module", "name"]},
        ),
        migrations.AddConstraint(
            model_name="workflowdefinition",
            constraint=models.UniqueConstraint(fields=("company", "name"), name="uniq_workflow_company_name"),
        ),
        migrations.CreateModel(
            name="IntegrationConfig",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("version", models.PositiveIntegerField(default=1)),
                ("category", models.CharField(choices=[("bank", "Bank"), ("payment", "Payment Provider"), ("email", "Email Provider"), ("sms", "SMS Provider"), ("whatsapp", "WhatsApp Provider"), ("carrier", "Shipping / Airline / Rail"), ("customs", "Customs System"), ("accounting", "Accounting System"), ("storage", "Cloud Storage")], db_index=True, max_length=30)),
                ("provider_name", models.CharField(max_length=120)),
                ("endpoint_url", models.URLField(blank=True)),
                ("is_enabled", models.BooleanField(default=False)),
                ("status", models.CharField(choices=[("not_configured", "Not Configured (Manual Mode)"), ("configured", "Configured"), ("error", "Error")], default="not_configured", max_length=20)),
                ("last_checked_at", models.DateTimeField(blank=True, null=True)),
                ("last_error", models.TextField(blank=True)),
                ("notes", models.TextField(blank=True)),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_set", to="accounts.company")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="%(app_label)s_%(class)s_created", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["category", "provider_name"]},
        ),
    ]
