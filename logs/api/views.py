import csv
import json

from django.http import HttpResponse
from django.utils import timezone
from django.utils.dateparse import parse_date
from django_filters import rest_framework as filters
from rest_framework import viewsets
from rest_framework.decorators import action

from core.models import AuditLog
from core.permissions import AnyOf, Capability
from core.services.audit import record_audit_log
from logs.api.serializers import (
    AuditLogSerializer,
    BroadcastLogSerializer,
    StaffActivityLogSerializer,
)
from logs.models import BroadcastLog, StaffActivityLog


class BroadcastLogViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Read-only endpoint for Jazlah Soho broadcast logs.
    Logs are populated by the Jazlah Soho sync service.
    """
    queryset = BroadcastLog.objects.all()
    serializer_class = BroadcastLogSerializer
    permission_classes = [Capability("logs.broadcast")]
    filterset_fields = ["program_name"]
    search_fields = ["program_name"]
    ordering_fields = ["air_date", "duration_seconds", "created_at"]


class CanViewStaffActivity(AnyOf):
    """The audit desk, or HR following up on its own staff (§2.D)."""
    permission_classes = [Capability("logs.staff_activity"), Capability("hr.view_activity_logs")]


class StaffActivityLogViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Read-only endpoint for the per-request staff activity trail.
    """
    queryset = StaffActivityLog.objects.select_related("user")
    serializer_class = StaffActivityLogSerializer
    permission_classes = [CanViewStaffActivity]
    filterset_fields = ["user", "action"]
    search_fields = ["action", "details"]
    ordering_fields = ["created_at"]

    def get_queryset(self):
        qs = super().get_queryset()
        # HR sees its staff; what clients do in their portal is for the
        # audit desk only.
        if Capability("logs.staff_activity")().has_permission(self.request, self):
            return qs
        return qs.exclude(user__role__name="client")


class AuditLogFilterSet(filters.FilterSet):
    # Part of the name is enough: "client" finds "clients.Client".
    entity = filters.CharFilter(field_name="entity", lookup_expr="icontains")

    class Meta:
        model = AuditLog
        fields = ["action", "entity", "entity_id", "actor"]


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    """
    GET /api/v1/logs/audit/ — the append-only business audit trail.

    Query parameters: action, entity, entity_id, actor (user id),
    date_from / date_to (YYYY-MM-DD), search (free text over action,
    entity, actor name and details). entity matches part of the name.

    GET /api/v1/logs/audit/export/ — the same filters, as a CSV file
    (at most EXPORT_LIMIT rows, newest first). Each export is itself
    recorded in the audit trail.
    """
    EXPORT_LIMIT = 50_000
    serializer_class = AuditLogSerializer
    permission_classes = [Capability("logs.audit")]
    filterset_class = AuditLogFilterSet
    # extra: so a client can be found by name or code.
    search_fields = ["action", "entity", "entity_id", "actor_repr", "extra"]
    ordering_fields = ["created_at", "action", "entity"]

    def get_queryset(self):
        qs = AuditLog.objects.all()
        params = self.request.query_params
        if date_from := parse_date(params.get("date_from") or ""):
            qs = qs.filter(created_at__date__gte=date_from)
        if date_to := parse_date(params.get("date_to") or ""):
            qs = qs.filter(created_at__date__lte=date_to)
        return qs

    @action(detail=False, methods=["get"], url_path="export")
    def export(self, request):
        qs = self.filter_queryset(self.get_queryset()).order_by("-created_at")
        rows = list(qs[: self.EXPORT_LIMIT + 1])
        truncated = len(rows) > self.EXPORT_LIMIT
        rows = rows[: self.EXPORT_LIMIT]

        stamp = timezone.localtime().strftime("%Y%m%d-%H%M")
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="audit-trail-{stamp}.csv"'
        response["Cache-Control"] = "private, no-store"
        response.write("\ufeff")  # so Excel reads the file as UTF-8
        writer = csv.writer(response)
        writer.writerow(["When", "Who", "Role", "Action", "Record type", "Record id", "Details"])
        for row in rows:
            writer.writerow([_csv_safe(v) for v in (
                timezone.localtime(row.created_at).strftime("%Y-%m-%d %H:%M:%S"),
                row.actor_repr,
                row.actor_role,
                row.action,
                row.entity,
                row.entity_id,
                json.dumps(row.extra, ensure_ascii=False, sort_keys=True) if row.extra else "",
            )])
        if truncated:
            writer.writerow([f"Only the newest {self.EXPORT_LIMIT} entries are included. Narrow the dates to see older ones."])

        filters = {k: v for k, v in request.query_params.items() if k not in ("page", "page_size")}
        record_audit_log(
            actor=request.user, action="audit_log.exported", entity="core.AuditLog", entity_id="",
            extra={"rows": len(rows), "filters": filters},
        )
        return response


def _csv_safe(value):
    """Stop a spreadsheet from running a cell as a formula (CSV injection)."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text

