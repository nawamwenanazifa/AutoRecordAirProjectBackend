from django.contrib.auth import get_user_model
from rest_framework import generics, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response

from accounts.api.permissions import CanActivateUsers, CanManageStaff, CanViewPresenterDirectory
from accounts.api.serializers import MeSerializer, PresenterOptionSerializer, UserSerializer
from accounts.selectors.user_selectors import list_staff
from accounts.services import set_user_active
from rest_framework import viewsets

User = get_user_model()


class MeView(generics.RetrieveUpdateAPIView):
    """The logged-in user's own profile - the frontend calls this once
    after login to know who's talking and what their role can do."""

    serializer_class = MeSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user


class UserViewSet(viewsets.ModelViewSet):
    """Staff registration (spec section 2.D)."""

    serializer_class = UserSerializer
    permission_classes = [CanManageStaff]

    def get_queryset(self):
        return list_staff()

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

