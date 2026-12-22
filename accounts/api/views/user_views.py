from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework import generics, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response

from accounts.api.filters import UserFilterSet
from accounts.api.permissions import CanActivateUsers, CanGrantAccess, CanManageStaff, CanViewPresenterDirectory
from accounts.api.serializers import MeSerializer, PresenterOptionSerializer, UserSerializer
from accounts.api.serializers.user_serializers import GrantAccessSerializer, PasswordSerializer, SystemUserSerializer
from accounts.selectors.user_selectors import list_staff, list_system_users
from core.permissions import AnyOf, Capability
from accounts.services import (
    grant_system_access,
    reset_user_password,
    revoke_system_access,
    set_user_active,
)
from rest_framework import viewsets

from core.constants.roles.roles import PRODUCER, PRODUCTION_MANAGER

User = get_user_model()


class MeView(generics.RetrieveUpdateAPIView):
    """The logged-in user's own profile - the frontend calls this once
    after login to know who's talking and what their role can do."""

    serializer_class = MeSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user


def personal_data_response(user, actor):
    from accounts.services.personal_data import export_personal_data

    doc = export_personal_data(user=user, actor=actor)
    response = Response(doc)
    response["Content-Disposition"] = f'attachment; filename="personal-data-{user.pk}.json"'
    response["Cache-Control"] = "private, no-store"
    return response


class MyPersonalDataView(generics.GenericAPIView):
    """GET — a copy of everything the system holds about you."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return personal_data_response(request.user, request.user)


class UserViewSet(viewsets.ModelViewSet):
    """Employees (spec section 2.D) and their system access.

    Registering an employee (POST /users/) creates no login. System access
    is a separate, audited step:

        POST /users/{id}/grant-access/   {username, password, role_id, permissions?}
        POST /users/{id}/revoke-access/  {reason}
        POST /users/{id}/set-password/   {password}

    For someone who is a system user from day one (an administrator, for
    example), both steps in one, saved together or not at all:

        GET  /users/system-users/        everyone who can sign in
        POST /users/system-users/        employee fields + {username, password, role_id}

    all behind staff.grant_access (Director and Admin by default).
    Filter the list with ?has_system_access=true|false.
    """

    serializer_class = UserSerializer
    permission_classes = [CanManageStaff]
    filterset_class = UserFilterSet

    # HR keeps the employee register; staff.manage covers the same for
    # management. System access has its own actions below.
    _BY_ACTION = {
        "list": "hr.view_staff",
        "retrieve": "hr.view_staff",
        "create": "hr.register_staff",
        "update": "hr.update_staff",
        "partial_update": "hr.update_staff",
    }

    def get_permissions(self):
        code = self._BY_ACTION.get(self.action)
        if code:
            return [type("EmployeeAccess", (AnyOf,), {"permission_classes": (CanManageStaff, Capability(code))})()]
        return super().get_permissions()
    search_fields = ["first_name", "last_name", "username", "employee_id", "email", "phone_number", "job_title"]

    def get_queryset(self):
        return list_staff().select_related("access_granted_by", "employee_type")

    def destroy(self, request, *args, **kwargs):
        # Employees are never deleted (their records hang off them);
        # deactivate instead.
        return Response(
            {"error": {"code": "NOT_ALLOWED", "message": "Employees cannot be deleted. Deactivate them instead."}},
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    def _respond(self, user):
        user.refresh_from_db()
        return Response(UserSerializer(user, context=self.get_serializer_context()).data)

    @action(
        detail=False, methods=["get"], url_path="system-users", permission_classes=[CanGrantAccess],
        serializer_class=SystemUserSerializer,
    )
    def system_users(self, request):
        """Everyone who can sign in. ?administrator=true gives the system
        administrators; role, department, is_active and search work too."""
        page = self.paginate_queryset(self.filter_queryset(list_system_users()))
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    @system_users.mapping.post
    def create_system_user(self, request):
        employee = UserSerializer(data=request.data, context=self.get_serializer_context())
        employee.is_valid(raise_exception=True)
        login = GrantAccessSerializer(data=request.data)
        login.is_valid(raise_exception=True)
        with transaction.atomic():
            user = employee.save()
            grant_system_access(
                user=user, actor=request.user,
                username=login.validated_data["username"],
                password=login.validated_data["password"],
                role=login.validated_data["role_id"],
                permissions=login.validated_data.get("permissions"),
            )
        user = list_system_users().get(pk=user.pk)
        return Response(self.get_serializer(user).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="grant-access", permission_classes=[CanGrantAccess])
    def grant_access(self, request, pk=None):
        user = self.get_object()
        s = GrantAccessSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        grant_system_access(
            user=user, actor=request.user,
            username=s.validated_data["username"],
            password=s.validated_data["password"],
            role=s.validated_data["role_id"],
            permissions=s.validated_data.get("permissions"),
        )
        return self._respond(user)

    @action(detail=True, methods=["post"], url_path="revoke-access", permission_classes=[CanGrantAccess])
    def revoke_access(self, request, pk=None):
        user = self.get_object()
        revoke_system_access(user=user, actor=request.user, reason=str(request.data.get("reason", "") or "")[:500])
        return self._respond(user)

    @action(detail=True, methods=["post"], url_path="set-password", permission_classes=[CanGrantAccess])
    def set_password(self, request, pk=None):
        user = self.get_object()
        s = PasswordSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        reset_user_password(user=user, actor=request.user, password=s.validated_data["password"])
        return self._respond(user)

    @action(detail=True, methods=["get"], url_path="personal-data", permission_classes=[CanGrantAccess])
    def personal_data(self, request, pk=None):
        """Everything held about this person, as a JSON download, for a
        data-subject access request (Data Protection and Privacy Act s.24)."""
        return personal_data_response(self.get_object(), request.user)

    @action(detail=True, methods=["post"], url_path="reset-2fa", permission_classes=[CanGrantAccess])
    def reset_two_factor(self, request, pk=None):
        """Clear a user's two-step sign-in (lost phone). They set it up
        again at their next sign-in if their role needs it."""
        from accounts.services.two_factor import reset_for_user

        user = self.get_object()
        reset_for_user(user=user, actor=request.user)
        return self._respond(user)

    @action(
        detail=False,
        methods=["get"],
        permission_classes=[CanViewPresenterDirectory],
        serializer_class=PresenterOptionSerializer,
    )
    def presenters(self, request):
        presenters = list_staff(role_slug="presenter").filter(
            is_active=True, is_active_staff=True
        )
        return Response(PresenterOptionSerializer(presenters, many=True).data, status=status.HTTP_200_OK)

    @action(
        detail=False,
        methods=["get"],
        permission_classes=[CanViewPresenterDirectory],
        serializer_class=PresenterOptionSerializer,
    )
    def producers(self, request):
        """Producers and production managers, for the producer box on a
        program. Same right as the presenter list: whoever sets up
        programs needs both."""
        producers = list_staff().filter(
            role__name__in=[PRODUCER, PRODUCTION_MANAGER], is_active=True, is_active_staff=True,
        )
        return Response(PresenterOptionSerializer(producers, many=True).data, status=status.HTTP_200_OK)

    def _set_active(self, request, active):
        user = self.get_object()
        reason = str(request.data.get("reason", "") or "")[:500]
        set_user_active(user=user, active=active, actor=request.user, reason=reason)
        user.refresh_from_db()
        return Response(UserSerializer(user, context=self.get_serializer_context()).data)

    @action(detail=True, methods=["post"], permission_classes=[CanActivateUsers])
    def deactivate(self, request, pk=None):
        """POST /users/{id}/deactivate/ {"reason": "..."} — block sign-in
        and end every open session; history is kept."""
        return self._set_active(request, False)

    @action(detail=True, methods=["post"], permission_classes=[CanActivateUsers])
    def reactivate(self, request, pk=None):
        """POST /users/{id}/reactivate/ — allow sign-in again."""
        return self._set_active(request, True)

