from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from clients.api.filters import ClientFilterSet
from clients.api.serializers import (
    ClientDetailSerializer,
    ClientListSerializer,
    ClientStatusActionSerializer,
    ClientStatusChangeSerializer,
)
from clients.api.serializers.portal_serializers import (
    PortalLoginCreateSerializer,
    PortalLoginSerializer,
    PortalPasswordSerializer,
)
from clients.constants import ClientStatus
from clients.selectors.client_activity import client_activity
from clients.selectors.client_selectors import get_status_history, list_clients
from clients.services.client_service import (
    audit_client_registered,
    audit_client_updated,
    delete_client,
    snapshot,
    transition_client_status,
)
from clients.services.portal_login_service import (
    create_portal_login,
    list_portal_logins,
    remove_portal_login,
    reset_portal_password,
)
from clients.api.permissions import (
    CanChangeClientStatus,
    CanDeleteClients,
    CanManageClientLogins,
    CanViewClientActivity,
    CanViewClients,
    CanWriteClients,
)
from logs.api.serializers import AuditLogSerializer


class ClientViewSet(viewsets.ModelViewSet):
    """List is lean; retrieve/create/update return the full nested
    payload including contacts."""

    filterset_class = ClientFilterSet
    search_fields = ["company_name", "first_name", "last_name", "client_code", "phone_number", "email"]
    ordering_fields = ["created_at", "company_name", "last_name", "status"]

    def get_permissions(self):
        if self.action in {"suspend", "blacklist", "reactivate"}:
            return [CanChangeClientStatus()]
        if self.action == "destroy":
            return [CanDeleteClients()]
        if self.action in {"create", "update", "partial_update"}:
            return [CanWriteClients()]
        if self.action == "activity":
            return [CanViewClientActivity()]
        if self.action in {"logins", "create_login", "login_password", "remove_login"}:
            return [CanManageClientLogins()]
        return [CanViewClients()]

    def get_queryset(self):
        return list_clients(search=self.request.query_params.get("search"))

    def get_serializer_class(self):
        return ClientListSerializer if self.action == "list" else ClientDetailSerializer

    @transaction.atomic
    def perform_create(self, serializer):
        audit_client_registered(client=serializer.save(), actor=self.request.user)

    @transaction.atomic
    def perform_update(self, serializer):
        before = snapshot(serializer.instance, serializer.validated_data)
        audit_client_updated(client=serializer.save(), before=before, actor=self.request.user)

    def perform_destroy(self, instance):
        delete_client(client=instance, actor=self.request.user)

    def _transition(self, request, new_status):
        client = self.get_object()
        serializer = ClientStatusActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        transition_client_status(client=client, new_status=new_status, actor=request.user, reason=serializer.validated_data.get("reason", ""))
        return Response(ClientDetailSerializer(client, context={"request": request}).data)

    @action(detail=True, methods=["post"])
    def suspend(self, request, pk=None):
        return self._transition(request, ClientStatus.SUSPENDED)

    @action(detail=True, methods=["post"])
    def blacklist(self, request, pk=None):
        return self._transition(request, ClientStatus.BLACKLISTED)

    @action(detail=True, methods=["post"])
    def reactivate(self, request, pk=None):
        return self._transition(request, ClientStatus.ACTIVE)

    @action(detail=True, methods=["get"])
    def status_history(self, request, pk=None):
        return Response(ClientStatusChangeSerializer(get_status_history(pk), many=True).data)

    @action(detail=True, methods=["get"])
    def activity(self, request, pk=None):
        """GET /clients/{id}/activity/ - the audit trail of one client:
        the client record, its contacts, bookings, invoices and payments."""
        page = self.paginate_queryset(client_activity(self.get_object()))
        return self.get_paginated_response(AuditLogSerializer(page, many=True).data)

    # --- the client's own logins to the client portal -----------------------
    @action(detail=True, methods=["get"])
    def logins(self, request, pk=None):
        """GET /clients/{id}/logins/ - who can sign in as this client."""
        return Response(PortalLoginSerializer(list_portal_logins(self.get_object()), many=True).data)

    @logins.mapping.post
    def create_login(self, request, pk=None):
        """POST /clients/{id}/logins/ {username, password}"""
        client = self.get_object()
        s = PortalLoginCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = create_portal_login(client=client, actor=request.user, **s.validated_data)
        return Response(PortalLoginSerializer(user).data, status=status.HTTP_201_CREATED)

    def _login(self, client, user_id):
        return get_object_or_404(list_portal_logins(client), pk=user_id)

    @action(detail=True, methods=["post"], url_path=r"logins/(?P<user_id>\d+)/set-password")
    def login_password(self, request, pk=None, user_id=None):
        """POST /clients/{id}/logins/{user_id}/set-password/ {password}"""
        client = self.get_object()
        s = PortalPasswordSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = reset_portal_password(
            client=client, user=self._login(client, user_id), actor=request.user, **s.validated_data,
        )
        return Response(PortalLoginSerializer(user).data)

    @action(detail=True, methods=["post"], url_path=r"logins/(?P<user_id>\d+)/remove")
    def remove_login(self, request, pk=None, user_id=None):
        """POST /clients/{id}/logins/{user_id}/remove/ {reason} - they are
        signed out and can no longer sign in; the history is kept."""
        client = self.get_object()
        user = remove_portal_login(
            client=client, user=self._login(client, user_id), actor=request.user,
            reason=str(request.data.get("reason", "") or "")[:500],
        )
        return Response(PortalLoginSerializer(user).data)
