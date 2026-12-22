"""
programs/api/views/airtime_slot_views.py
========================================

Airtime slot endpoints.

No generic POST — slots are created only via the `schedule` action,
which runs the three §2.E gates in the service layer. There is a
deliberate reason for this: the create path is where the payment gate
must fire, and exposing a plain ModelViewSet create would let a
scheduling request bypass the gate.
"""
from collections import Counter
from datetime import date, timedelta

from django.db.models import Q
from django.utils import timezone
from core.validators.uploads import check_upload
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from clients.selectors.portal import is_portal_user, own_records
from core.access import user_has_capability
from programs.api.filters import AirtimeSlotFilter
from programs.api.permissions import (
    CanScheduleAirtime,
    CanClearAirtime,
    CanLogCompletion,
    CanViewAllAirtime,
)
from programs.api.serializers import (
    AirtimeBookingCreateSerializer,
    AirtimeSlotBlockSerializer,
    AirtimeSlotChangeSerializer,
    AirtimeSlotCreateSerializer,
    AirtimeSlotDetailSerializer,
    AirtimeSlotListSerializer,
    RunningOrderSlotSerializer,
)
from programs.models import AirtimeSlot
from programs.selectors import for_presenter, list_airtime_slots, running_order
from programs.services import (
    block_airtime_slot,
    book_airtime,
    change_airtime_slot,
    clear_airtime_booking,
    clear_airtime_slot,
    create_airtime_slot,
    log_airtime_completion,
)


# --- Row visibility ---------------------------------------------------------
def _has_full_visibility(user):
    return user_has_capability(user, "airtime.view_all")


class AirtimeSlotViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AirtimeSlot.objects.with_details()
    filterset_class = AirtimeSlotFilter

    def get_queryset(self):
        user = self.request.user
        qs = super().get_queryset()
        
        # 1. Client portal users
        if is_portal_user(user):
            return own_records(qs, user)
            
        # 2. Presenters see their directly assigned or program-assigned slots
        # for today and the next seven days.
        if user.role and user.role.name == "presenter":
            today = timezone.localdate()
            return qs.filter(
                Q(presenter=user) | Q(program__presenter=user),
                scheduled_start__date__range=(today, today + timedelta(days=7)),
            ).distinct().order_by("scheduled_start")
            
        # 3. Admins/Directors
        if not _has_full_visibility(user):
            return for_presenter(user_id=user.pk)
            
        return list_airtime_slots(filters=self.request.query_params)

    def get_serializer_class(self):
        if self.action == "list":
            return AirtimeSlotListSerializer
        if self.action == "schedule":
            return AirtimeSlotCreateSerializer
        if self.action == "book":
            return AirtimeBookingCreateSerializer
        if self.action == "block":
            return AirtimeSlotBlockSerializer
        if self.action == "change":
            return AirtimeSlotChangeSerializer
        return AirtimeSlotDetailSerializer

    def get_permissions(self):
        if self.action in {"schedule", "book"}:
            return [CanScheduleAirtime()]
        if self.action == "on_air":
            return [CanViewAllAirtime()]
        if self.action in {"clear", "block", "change"}:
            return [CanClearAirtime()]
        if self.action == "complete":
            return [CanLogCompletion()]
        return [IsAuthenticated()]

    @action(detail=False, methods=["get"], url_path="on-air")
    def on_air(self, request):
        """GET /programs/airtime-slots/on-air/?date=YYYY-MM-DD — the day's
        running order (today by default), whole and unpaginated."""
        raw = request.query_params.get("date")
        try:
            day = date.fromisoformat(raw) if raw else timezone.localdate()
        except ValueError:
            return Response({"error": "Give the date as YYYY-MM-DD."}, status=status.HTTP_400_BAD_REQUEST)
        now = timezone.now()
        slots = RunningOrderSlotSerializer(
            running_order(day=day), many=True, context={"request": request, "now": now},
        ).data
        return Response({
            "date": day,
            "is_today": day == timezone.localdate(),
            "now": now,
            "counts": Counter(slot["state"] for slot in slots),
            "slots": slots,
        })

    @action(detail=False, methods=["post"])
    def schedule(self, request):
        """POST /programs/airtime-slots/schedule/ — three §2.E gates apply.

        The service layer resolves both program_id and client_id and
        raises the appropriate domain exceptions (ProgramNotFound,
        ClientNotFound, ProgramNotApproved, ClientNotActive,
        PaymentGateNotSatisfied, AirtimeOverlap). The view passes the
        raw IDs through and lets the global exception handler translate.
        """
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        slot = create_airtime_slot(
            program_id=data["program"],
            client_id=data["client"],
            scheduled_start=data["scheduled_start"],
            scheduled_end=data["scheduled_end"],
            presenter=data.get("presenter"),
            ad_copy=data.get("ad_copy", ""),
            enrollment_id=data.get("enrollment"),
            actor=request.user,
        )
        return Response(
            AirtimeSlotDetailSerializer(slot, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=False, methods=["post"])
    def book(self, request):
        """POST /programs/airtime-slots/book/ — schedule a whole booking.

        Takes the frequency, period, days, times and duration, and creates
        every airing, or none if any of them fails a gate.
        """
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        booking = book_airtime(
            program_id=data["program"],
            client_id=data["client"],
            enrollment_id=data.get("enrollment"),
            presenter=data.get("presenter"),
            frequency=data["frequency"],
            period_start=data["period_start"],
            period_end=data["period_end"],
            weekdays=data["weekdays"],
            times=data["times"],
            duration_seconds=data["duration_seconds"],
            ad_copy=data["ad_copy"],
            instructions=data["instructions"],
            actor=request.user,
        )
        return Response(
            {"id": str(booking.pk), "total_airings": booking.total_airings},
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"])
    def clear(self, request, pk=None):
        """POST /programs/airtime-slots/{id}/clear/ — Programs Director only.

        With ``{"whole_booking": true}`` every pending airing in the same
        booking is cleared together.
        """
        clear = clear_airtime_booking if request.data.get("whole_booking") is True else clear_airtime_slot
        slot = clear(slot_id=pk, actor=request.user)
        return Response(AirtimeSlotDetailSerializer(slot, context={"request": request}).data)

    @action(detail=True, methods=["post"])
    def block(self, request, pk=None):
        """POST /programs/airtime-slots/{id}/block/ — take it off air."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        slot = block_airtime_slot(slot_id=pk, actor=request.user, **serializer.validated_data)
        return Response(AirtimeSlotDetailSerializer(slot, context={"request": request}).data)

    @action(detail=True, methods=["post"])
    def change(self, request, pk=None):
        """POST /programs/airtime-slots/{id}/change/ — new time, presenter or script."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        slot = change_airtime_slot(slot_id=pk, actor=request.user, **serializer.validated_data)
        return Response(AirtimeSlotDetailSerializer(slot, context={"request": request}).data)

    @action(detail=True, methods=["post"], parser_classes=[MultiPartParser, FormParser, JSONParser])
    def complete(self, request, pk=None):
        """POST /programs/airtime-slots/{id}/complete/ — log the airing and attach proof."""
        slot = log_airtime_completion(
            slot_id=pk,
            actor=request.user,
            notes=request.data.get("notes", ""),
            # Presenters, producers and engineers may only log their own slots.
            restrict_to_own=not user_has_capability(request.user, "airtime.clear"),
        )
        
        if "completion_proof" in request.FILES:
            proof = request.FILES["completion_proof"]
            check_upload(proof)
            slot.completion_proof = proof
            slot.save()

        return Response(AirtimeSlotDetailSerializer(slot, context={"request": request}).data)

