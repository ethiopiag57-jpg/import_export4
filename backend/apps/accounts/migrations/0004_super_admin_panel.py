# Hand-written Django migration for Super Admin Panel extensions

import uuid
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0003_section02_employees_dynamic_roles"),
    ]

    operations = [
        migrations.AddField(model_name="subscriptionplan", name="annual_price", field=models.DecimalField(blank=True, decimal_places=2, max_digits=14, null=True)),
        migrations.AddField(model_name="subscriptionplan", name="api_rate_limit", field=models.PositiveIntegerField(blank=True, null=True)),
        migrations.AddField(model_name="subscriptionplan", name="billing_interval", field=models.CharField(choices=[("monthly", "Monthly"), ("annual", "Annual")], default="monthly", max_length=20)),
        migrations.AddField(model_name="subscriptionplan", name="max_monthly_transactions", field=models.PositiveIntegerField(blank=True, null=True)),
        migrations.AddField(model_name="subscriptionplan", name="trial_days", field=models.PositiveIntegerField(default=14)),
        migrations.CreateModel(
            name="PlatformModule",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("code", models.CharField(db_index=True, max_length=40, unique=True)),
                ("name", models.CharField(max_length=120)),
                ("description", models.TextField(blank=True)),
                ("icon", models.CharField(default="box", max_length=40)),
                ("is_enabled", models.BooleanField(default=True)),
                ("dependencies", models.JSONField(blank=True, default=list)),
                ("config", models.JSONField(blank=True, default=dict)),
                ("sort_order", models.PositiveIntegerField(default=0)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"ordering": ["sort_order", "name"]},
        ),
        migrations.CreateModel(
            name="PlatformSetting",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("platform_name", models.CharField(default="T Docs 2.0", max_length=120)),
                ("default_language", models.CharField(default="en", max_length=10)),
                ("supported_languages", models.JSONField(blank=True, default=list)),
                ("default_timezone", models.CharField(default="UTC", max_length=64)),
                ("supported_currencies", models.JSONField(blank=True, default=list)),
                ("maintenance_mode", models.BooleanField(default=False)),
                ("maintenance_message", models.CharField(blank=True, max_length=255)),
                ("password_min_length", models.PositiveSmallIntegerField(default=10)),
                ("login_max_attempts", models.PositiveSmallIntegerField(default=5)),
                ("session_timeout_seconds", models.PositiveIntegerField(default=28800)),
                ("smtp_host", models.CharField(blank=True, max_length=255)),
                ("sms_provider", models.CharField(blank=True, max_length=80)),
                ("storage_backend", models.CharField(default="local_private", max_length=40)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("version", models.PositiveIntegerField(default=1)),
                ("updated_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="updated_platform_settings", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.CreateModel(
            name="SupportTicket",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("number", models.CharField(db_index=True, max_length=32, unique=True)),
                ("subject", models.CharField(max_length=255)),
                ("description", models.TextField()),
                ("priority", models.CharField(choices=[("low", "Low"), ("medium", "Medium"), ("high", "High"), ("urgent", "Urgent")], default="medium", max_length=20)),
                ("status", models.CharField(choices=[("new", "New"), ("open", "Open"), ("in_progress", "In Progress"), ("waiting_company", "Waiting for Company"), ("resolved", "Resolved"), ("closed", "Closed")], db_index=True, default="new", max_length=20)),
                ("messages", models.JSONField(blank=True, default=list)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("assigned_to", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="assigned_tickets", to=settings.AUTH_USER_MODEL)),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="support_tickets", to="accounts.company")),
                ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="submitted_tickets", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-created_at"]},
        ),
    ]
