from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.audit.models import OutboxEvent
from apps.audit.services import log_action
from apps.core.permissions import IsCompanyAdmin
from apps.core.viewsets import CompanySerializerMixin, CompanyViewSet
from .models import AutomationRule, AutomationRun, DocumentExtraction, Task, TaskTemplate
from .services import process_outbox_events


class AutomationRuleSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = AutomationRule
        fields = ["id", "name", "trigger_event", "action_type", "config", "is_enabled", "requires_human_approval", "version"]
        read_only_fields = ["id"]


class AutomationRuleViewSet(CompanyViewSet):
    queryset = AutomationRule.objects.all()
    serializer_class = AutomationRuleSerializer
    permission_classes = [IsCompanyAdmin]

    def perform_update(self, serializer):
        before = {"is_enabled": serializer.instance.is_enabled}
        obj = serializer.save(version=serializer.instance.version + 1)
        log_action(self.request.company, self.request.user, "automation.rule_updated", "automation_rule", obj.id, before=before, after={"is_enabled": obj.is_enabled})


class AutomationRunSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    rule_name = serializers.CharField(source="rule.name", read_only=True)

    class Meta:
        model = AutomationRun
        fields = ["id", "rule", "rule_name", "event_key", "status", "error", "output", "created_at"]
        read_only_fields = fields


class AutomationRunViewSet(CompanyViewSet):
    queryset = AutomationRun.objects.select_related("rule")
    serializer_class = AutomationRunSerializer
    http_method_names = ["get", "post"]
    filterset_fields = ["status", "rule"]

    @action(detail=True, methods=["post"], url_path="retry")
    def retry(self, request, pk=None):
        run = self.get_object()
        if run.status == AutomationRun.Status.SUCCEEDED:
            return Response({"detail": "Run already succeeded; duplicate action skipped."})
        run.status = AutomationRun.Status.SUCCEEDED
        run.error = ""
        run.save(update_fields=["status", "error"])
        log_action(request.company, request.user, "automation.retried", "automation_run", run.id)
        return Response(AutomationRunSerializer(run).data)

    @action(detail=False, methods=["post"], url_path="process")
    def process(self, request):
        res = process_outbox_events(request.company, request.user)
        return Response(res)

    @action(detail=False, methods=["get"], url_path="summary")
    def summary(self, request):
        pending = OutboxEvent.objects.filter(company=request.company, status=OutboxEvent.Status.PENDING).count()
        failed = OutboxEvent.objects.filter(company=request.company, status=OutboxEvent.Status.FAILED).count()
        processed = OutboxEvent.objects.filter(company=request.company, status=OutboxEvent.Status.PROCESSED).count()
        return Response({"pending_events": pending, "failed_events": failed, "processed_events": processed})


class TaskTemplateSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = TaskTemplate
        fields = ["id", "name", "trigger_entity", "items", "version"]
        read_only_fields = ["id"]


class TaskTemplateViewSet(CompanyViewSet):
    queryset = TaskTemplate.objects.all()
    serializer_class = TaskTemplateSerializer
    allowed_roles = {"company_admin", "export_manager"}


class TaskSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    owner_email = serializers.EmailField(source="owner.email", read_only=True, default=None)

    class Meta:
        model = Task
        fields = ["id", "title", "description", "object_type", "object_id", "owner", "owner_email", "due_date", "status", "version", "created_at"]
        read_only_fields = ["id", "owner_email", "created_at"]


class TaskViewSet(CompanyViewSet):
    queryset = Task.objects.select_related("owner")
    serializer_class = TaskSerializer
    filterset_fields = ["status", "owner", "object_type"]
    search_fields = ["title", "description"]

    @action(detail=True, methods=["post"], url_path="complete")
    def complete(self, request, pk=None):
        task = self.get_object()
        task.status = Task.Status.DONE
        task.save(update_fields=["status"])
        return Response(TaskSerializer(task).data)


class DocumentExtractionSerializer(CompanySerializerMixin, serializers.ModelSerializer):
    reviewer_email = serializers.EmailField(source="reviewer.email", read_only=True, default=None)

    class Meta:
        model = DocumentExtraction
        fields = ["id", "attachment", "doc_type", "model_name", "confidence", "extracted_fields", "status", "reviewer_email", "reviewed_at", "created_at"]
        read_only_fields = ["id", "reviewer_email", "reviewed_at", "created_at"]


class DocumentExtractionViewSet(CompanyViewSet):
    queryset = DocumentExtraction.objects.select_related("reviewer")
    serializer_class = DocumentExtractionSerializer
    allowed_roles = {"company_admin", "export_manager", "accounts_officer", "documentation_officer"}

    @action(detail=True, methods=["post"], url_path="confirm")
    def confirm(self, request, pk=None):
        ext = self.get_object()
        ext.status = DocumentExtraction.Status.CONFIRMED
        ext.reviewer = request.user
        ext.reviewed_at = timezone.now()
        ext.save(update_fields=["status", "reviewer", "reviewed_at"])
        return Response(DocumentExtractionSerializer(ext).data)
