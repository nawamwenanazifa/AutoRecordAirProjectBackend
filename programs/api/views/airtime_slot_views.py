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
from datetime import timedelta

from django.db.models import Q
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.constants.roles.role_groups import PROGRAM_AUTHORITIES
from programs.api.filters import AirtimeSlotFilter
from programs.api.permissions import (
    CanScheduleAirtime,
    CanClearAirtime,
    CanLogCompletion,
)
from programs.api.serializers import (
    AirtimeSlotCreateSerializer,
    AirtimeSlotDetailSerializer,
    AirtimeSlotListSerializer,
)
from programs.models import AirtimeSlot
from programs.selectors import for_presenter, list_airtime_slots
from programs.services import (
    clear_airtime_slot,
    create_airtime_slot,
    log_airtime_completion,
)


# --- Row visibility ---------------------------------------------------------
_FULL_VISIBILITY_ROLES = frozenset({
    "programs_director", "station_manager", "director", "admin",
})


def _has_full_visibility(user):
    return bool(
        getattr(user, "active_role_slugs", frozenset()) & _FULL_VISIBILITY_ROLES
    )


class AirtimeSlotViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AirtimeSlot.objects.all()
    filterset_class = AirtimeSlotFilter

    def get_queryset(self):
        user = self.request.user
        qs = super().get_queryset()
        
        # 1. Client portal users
        if user.role and user.role.name == "client" and user.client:
            return qs.filter(client=user.client)
            
        # 2. Presenters see their directly assigned or program-assigned slots
        # for today and the next seven days.
        if user.role and user.role.name == "presenter":
            today = timezone.localdate()
            return qs.filter(
                Q(presenter=user) | Q(program__presenter=user),
                scheduled_start__date__range=(today, today + timedelta(days=7)),
            ).select_related("presenter", "program", "client").distinct().order_by("scheduled_start")
            
        # 3. Admins/Directors
        if not _has_full_visibility(user):
            return for_presenter(user_id=user.pk)
            
        return list_airtime_slots(filters=self.request.query_params)

    def get_serializer_class(self):
        if self.action == "list":
            return AirtimeSlotListSerializer
        if self.action == "schedule":
            return AirtimeSlotCreateSerializer
        return AirtimeSlotDetailSerializer

    def get_permissions(self):
        if self.action == "schedule":
            return [CanScheduleAirtime()]
        if self.action == "clear":
            return [CanClearAirtime()]
        if self.action == "complete":
            return [CanLogCompletion()]
        return [IsAuthenticated()]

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
            actor=request.user,
        )
        return Response(
            AirtimeSlotDetailSerializer(slot, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"])
    def clear(self, request, pk=None):
        """POST /programs/airtime-slots/{id}/clear/ — Programs Director only."""
        slot = clear_airtime_slot(slot_id=pk, actor=request.user)
        return Response(AirtimeSlotDetailSerializer(slot).data)

    @action(detail=True, methods=["post"], parser_classes=[MultiPartParser, FormParser, JSONParser])
    def complete(self, request, pk=None):
        """POST /programs/airtime-slots/{id}/complete/ — log the airing and attach proof."""
        slugs = getattr(request.user, "active_role_slugs", frozenset())
        slot = log_airtime_completion(
            slot_id=pk,
            actor=request.user,
            notes=request.data.get("notes", ""),
            # Presenters, producers and engineers may only log their own slots.
            restrict_to_own=not (request.user.is_superuser or slugs & PROGRAM_AUTHORITIES),
        )
        
        if "completion_proof" in request.FILES:
            slot.completion_proof = request.FILES["completion_proof"]
            slot.save()
            
        return Response(AirtimeSlotDetailSerializer(slot).data)
