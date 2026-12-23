"""
programs/api/views/show_log_views.py
====================================

Customer show logs: every show booked for a client, whether it aired,
the proof of airing, and whether the customer confirmed it was done.

    GET  /programs/show-logs/                  list (filters below)
    GET  /programs/show-logs/summary/          counts per state for the same filters
    GET  /programs/show-logs/{id}/             one show
    POST /programs/show-logs/{id}/confirm/     record the customer's confirmation or dispute

Filters: client (UUID), state (scheduled | aired | confirmed | disputed),
from / to (YYYY-MM-DD, on the scheduled date), search (client name or code).

Reading needs ``showlog.view``; recording a confirmation needs
``showlog.confirm``. Both are toggled in Settings like every other right.
"""
from django.db.models import Count, Q
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from programs.api.permissions import CanConfirmShow, CanViewShowLogs
from programs.api.serializers import CustomerConfirmationSerializer, ShowLogSerializer
from programs.constants import CustomerConfirmationStatus
from programs.models import AirtimeSlot
from programs.services import record_customer_confirmation

_PENDING = CustomerConfirmationStatus.PENDING

STATE_FILTERS = {
    "scheduled": Q(completion_logged_at__isnull=True),
    "aired": Q(completion_logged_at__isnull=False, customer_confirmation_status=_PENDING),
    "confirmed": Q(customer_confirmation_status=CustomerConfirmationStatus.CONFIRMED),
    "disputed": Q(customer_confirmation_status=CustomerConfirmationStatus.DISPUTED),
}


class ShowLogViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ShowLogSerializer

    def get_permissions(self):
        if self.action == "confirm":
            return [CanConfirmShow()]
        return [CanViewShowLogs()]

    def get_queryset(self):
        qs = AirtimeSlot.objects.select_related(
            "client", "program", "presenter", "completed_by",
            "enrollment__product", "booking", "customer_confirmation_recorded_by",
        ).order_by("-scheduled_start")
        if self.action != "list" and self.action != "summary":
            return qs
        # The station's own programs have no customer to confirm them.
        qs = qs.exclude(client__is_station=True)
        return self._filter(qs, include_state=self.action == "list")

    def _filter(self, qs, *, include_state=True):
        p = self.request.query_params
        if client := p.get("client"):
            qs = qs.filter(client_id=client)
        if search := (p.get("search") or "").strip():
            qs = qs.filter(
                Q(client__company_name__icontains=search)
                | Q(client__first_name__icontains=search)
                | Q(client__last_name__icontains=search)
                | Q(client__client_code__icontains=search)
            )
        if start := p.get("from"):
            qs = qs.filter(scheduled_start__date__gte=start)
        if end := p.get("to"):
            qs = qs.filter(scheduled_start__date__lte=end)
        if include_state and (state := p.get("state")) in STATE_FILTERS:
            qs = qs.filter(STATE_FILTERS[state])
        return qs

    @action(detail=False, methods=["get"])
    def summary(self, request):
        """Counts per state, so the page can show totals above the table."""
        counts = self.get_queryset().aggregate(
            total=Count("id"),
            **{name: Count("id", filter=q) for name, q in STATE_FILTERS.items()},
        )
        return Response(counts)

    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        body = CustomerConfirmationSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        slot = record_customer_confirmation(
            slot_id=pk,
            actor=request.user,
            status=data["status"],
            channel=data["channel"],
            contact_name=data.get("contact_name", ""),
            note=data.get("note", ""),
        )
        slot = self.get_queryset().get(pk=slot.pk)
        return Response(ShowLogSerializer(slot, context={"request": request}).data, status=status.HTTP_200_OK)
