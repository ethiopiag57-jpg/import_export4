from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.core.permissions import IsCompanyAdmin
from .models import AuditLog, Notification, OutboxEvent


class AuditLogSerializer(serializers.ModelSerializer):
    actor_email = serializers.EmailField(source="actor.email", read_only=True, default=None)

    class Meta:
        model = AuditLog
        fields = ["id", "actor_email", "action", "object_type", "object_id", "before", "after", "request_id", "at"]


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AuditLogSerializer
    permission_classes = [IsAuthenticated, IsCompanyAdmin]
    filterset_fields = ["action", "object_type", "object_id"]
    search_fields = ["action", "object_type", "object_id"]

    def get_queryset(self):
        company = getattr(self.request, "company", None)
        if not company:
            return AuditLog.objects.none()
        return AuditLog.objects.filter(company=company).select_related("actor")


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ["id", "title", "message", "level", "link", "is_read", "created_at"]
        read_only_fields = ["id", "title", "message", "level", "link", "created_at"]


class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["is_read", "level"]

    def get_queryset(self):
        company = getattr(self.request, "company", None)
        if not company:
            return Notification.objects.none()
        return Notification.objects.filter(company=company, user=self.request.user)

    @action(detail=True, methods=["post"], url_path="read")
    def mark_read(self, request, pk=None):
        n = self.get_object()
        n.is_read = True
        n.save(update_fields=["is_read"])
        return Response(NotificationSerializer(n).data)

    @action(detail=False, methods=["post"], url_path="read-all")
    def mark_all_read(self, request):
        self.get_queryset().filter(is_read=False).update(is_read=True)
        return Response({"detail": "All notifications marked read."})


class OutboxEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = OutboxEvent
        fields = ["id", "event_type", "event_key", "payload", "status", "attempts", "last_error", "created_at", "processed_at"]


class OutboxEventViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = OutboxEventSerializer
    permission_classes = [IsAuthenticated, IsCompanyAdmin]
    filterset_fields = ["status", "event_type"]

    def get_queryset(self):
        company = getattr(self.request, "company", None)
        if not company:
            return OutboxEvent.objects.none()
        return OutboxEvent.objects.filter(company=company)
