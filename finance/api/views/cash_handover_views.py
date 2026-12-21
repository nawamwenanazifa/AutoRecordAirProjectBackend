"""finance/api/views/cash_handover_views.py

    GET  /finance/collections/?date=YYYY-MM-DD   what came in on a day
    GET  /finance/cash-handovers/                handovers (own, or all for finance)
    POST /finance/cash-handovers/                hand over cash for a shift
    GET  /finance/cash-handovers/{id}/           one handover (the report)
    POST /finance/cash-handovers/{id}/receive/   finance desk acknowledges it
"""
from datetime import date

from django.contrib.auth import get_user_model
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from core.access import user_has_capability
from core.permissions import BaseAppPermission, Capability
from finance.models import CashHandover
from finance.services.cash_handover_service import (
    create_handover,
    day_collections,
    receive_handover,
)


class CanSeeCollections(BaseAppPermission):
    """Front desk (cash handover right) or anyone who may view finance."""

    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        if user is not None and (
            user_has_capability(user, "finance.cash_handover")
            or user_has_capability(user, "finance.view")
        ):
            return True
        return self.deny(
            request, view, "Your access rights do not allow seeing collections.",
            code="CAPABILITY_REQUIRED", extra={"required_capability": "finance.cash_handover"},
        )


def _parse_day(value):
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise serializers.ValidationError({"date": "Use the format YYYY-MM-DD."})


class CollectionsView(APIView):
    permission_classes = [CanSeeCollections]

    def get(self, request):
        from django.utils import timezone

        value = request.query_params.get("date")
        day = _parse_day(value) if value else timezone.localdate()
        return Response(day_collections(day=day, user=request.user))


class CashHandoverSerializer(serializers.ModelSerializer):
    handed_by_name = serializers.SerializerMethodField()
    received_by_name = serializers.SerializerMethodField()
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = CashHandover
        fields = [
            "id", "reference_number",
            "handed_by", "handed_by_name", "shift_date",
            "clock_in", "clock_out", "shift_minutes",
            "cash_collected", "total_receipts", "receipts_count",
            "amount_handed_over", "variance", "currency", "notes",
            "status", "status_display",
            "received_by", "received_by_name", "received_at",
            "created_at",
        ]
        read_only_fields = fields

    @staticmethod
    def _name(user):
        return (user.get_full_name() or user.username) if user else ""

    def get_handed_by_name(self, obj):
        return self._name(obj.handed_by)

    def get_received_by_name(self, obj):
        return self._name(obj.received_by)


class CashHandoverCreateSerializer(serializers.Serializer):
    shift_date = serializers.DateField(required=False)
    amount_handed_over = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=0)
    handed_by = serializers.PrimaryKeyRelatedField(
        queryset=get_user_model().objects.all(), required=False, allow_null=True,
    )
    notes = serializers.CharField(required=False, allow_blank=True)


class CashHandoverReceiveSerializer(serializers.Serializer):
    notes = serializers.CharField(required=False, allow_blank=True)


class CashHandoverViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = CashHandoverSerializer

    def get_queryset(self):
        qs = CashHandover.objects.filter(is_deleted=False).select_related("handed_by", "received_by")
        user = self.request.user
        if not user_has_capability(user, "finance.view"):
            qs = qs.filter(handed_by=user)
        params = self.request.query_params
        if params.get("date"):
            qs = qs.filter(shift_date=_parse_day(params["date"]))
        if params.get("status"):
            qs = qs.filter(status=params["status"])
        return qs

    def get_permissions(self):
        if self.action == "receive":
            return [Capability("finance.confirm_payment")()]
        if self.action == "create":
            return [Capability("finance.cash_handover")()]
        return [CanSeeCollections()]

    def create(self, request):
        from django.utils import timezone

        data = CashHandoverCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        v = data.validated_data
        handed_by = v.get("handed_by") or request.user
        # Handing over for someone else is a supervisor's job.
        if handed_by.pk != request.user.pk and not user_has_capability(request.user, "finance.confirm_payment"):
            return Response(
                {"error": {"code": "PERMISSION_DENIED",
                           "message": "You can only hand over cash for your own shift."}},
                status=status.HTTP_403_FORBIDDEN,
            )
        handover = create_handover(
            handed_by=handed_by,
            shift_date=v.get("shift_date") or timezone.localdate(),
            amount_handed_over=v["amount_handed_over"],
            actor=request.user,
            notes=v.get("notes", ""),
        )
        return Response(CashHandoverSerializer(handover).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def receive(self, request, pk=None):
        data = CashHandoverReceiveSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        handover = receive_handover(handover_id=pk, actor=request.user, notes=data.validated_data.get("notes", ""))
        return Response(CashHandoverSerializer(handover).data)
