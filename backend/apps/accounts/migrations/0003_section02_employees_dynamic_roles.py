# Hand-written Django migration matching accounts/0002_section01_platform_multi_company.py

import uuid
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0002_section01_platform_multi_company"),
        ("inventory", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="Permission",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("code", models.CharField(db_index=True, max_length=80, unique=True)),
                ("module", models.CharField(db_index=True, max_length=40)),
                ("action", models.CharField(max_length=40)),
                ("description", models.CharField(blank=True, max_length=255)),
            ],
            options={"ordering": ["module", "action"]},
        ),
        migrations.CreateModel(
            name="Role",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("name", models.CharField(max_length=120)),
                ("code", models.CharField(max_length=60)),
                ("description", models.TextField(blank=True)),
                ("approval_limit", models.DecimalField(blank=True, decimal_places=2, help_text="Null means unlimited approval authority", max_digits=18, null=True)),
                ("data_scope", models.CharField(choices=[("company", "Company-wide"), ("branch", "Branch-level"), ("department", "Department-level"), ("warehouse", "Warehouse-level"), ("assigned", "Assigned Records Only"), ("own", "Created By User Only")], default="own", max_length=20)),
                ("is_active", models.BooleanField(default=True)),
                ("is_system", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("version", models.PositiveIntegerField(default=1)),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="custom_roles", to="accounts.company")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="created_roles", to=settings.AUTH_USER_MODEL)),
                ("department", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="roles", to="accounts.department")),
                ("permissions", models.ManyToManyField(blank=True, related_name="roles", to="accounts.permission")),
            ],
            options={"ordering": ["name"]},
        ),
        migrations.AddConstraint(
            model_name="role",
            constraint=models.UniqueConstraint(fields=("company", "code"), name="uniq_role_company_code"),
        ),
        migrations.CreateModel(
            name="EmployeeProfile",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("employee_no", models.CharField(blank=True, db_index=True, max_length=40)),
                ("phone", models.CharField(blank=True, max_length=64)),
                ("job_title", models.CharField(blank=True, max_length=120)),
                ("employment_status", models.CharField(choices=[("active", "Active"), ("on_leave", "On Leave"), ("suspended", "Suspended"), ("terminated", "Terminated")], db_index=True, default="active", max_length=20)),
                ("date_joined", models.DateField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("version", models.PositiveIntegerField(default=1)),
                ("branch", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="employees", to="accounts.companybranch")),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="employees", to="accounts.company")),
                ("department", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="employees", to="accounts.department")),
                ("membership", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="employee_profile", to="accounts.membership")),
                ("roles", models.ManyToManyField(blank=True, related_name="employees", to="accounts.role")),
                ("supervisor", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="direct_reports", to=settings.AUTH_USER_MODEL)),
                ("warehouses", models.ManyToManyField(blank=True, related_name="assigned_employees", to="inventory.warehouse")),
            ],
            options={"ordering": ["membership__user__name", "membership__user__email"]},
        ),
        migrations.AddConstraint(
            model_name="employeeprofile",
            constraint=models.UniqueConstraint(condition=models.Q(("employee_no", ""), _negated=True), fields=("company", "employee_no"), name="uniq_employee_no_per_company"),
        ),
    ]
