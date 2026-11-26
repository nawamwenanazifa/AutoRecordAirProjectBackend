"""
programs/api/views/presenter_assignment_views.py
================================================

Presenter assignment management. Writes go through the service layer
which enforces "one primary per program" and "no duplicate assignment".
"""
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from accounts.models import User
from programs.api.filters import PresenterAssignmentFilter
from programs.api.permissions import CanUpdateProgram
from programs.api.serializers import (
    PresenterAssignmentCreateSerializer,
    PresenterAssignmentSerializer,
)
from programs.models import PresenterAssignment
from programs.services import assign_presenter, remove_presenter


class PresenterAssignmentViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = PresenterAssignment.objects.select_related("program", "presenter")
    serializer_class = PresenterAssignmentSerializer
    filterset_class = PresenterAssignmentFilter

    def get_queryset(self):
        qs = super().get_queryset()
        # A presenter sees only their own assignments.
        user = self.request.user
        slugs = getattr(user, "active_role_slugs", frozenset())
        if "presenter" in slugs and not (
            slugs & {"programs_director", "station_manager", "director", "admin"}
        ):
            qs = qs.filter(presenter=user)
        return qs

    def get_serializer_class(self):
        if self.action == "assign":
            return PresenterAssignmentCreateSerializer
        return PresenterAssignmentSerializer

    def get_permissions(self):
        if self.action in {"assign", "remove"}:
            return [CanUpdateProgram()]
        return [IsAuthenticated()]

    @action(detail=False, methods=["post"])
    def assign(self, request):
        """POST /programs/presenter-assignments/assign/ — attach a presenter."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        presenter = User.objects.get(pk=data["presenter"])
        assignment = assign_presenter(
            program_id=data["program"],
            presenter=presenter,
            actor=request.user,
            is_primary=data.get("is_primary", False),
        )
        return Response(
            PresenterAssignmentSerializer(assignment).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"])
    def remove(self, request, pk=None):
        """POST /programs/presenter-assignments/{id}/remove/ — soft-delete."""
        assignment = remove_presenter(assignment_id=pk, actor=request.user)
        return Response(
            PresenterAssignmentSerializer(assignment).data,
            status=status.HTTP_200_OK,
        )