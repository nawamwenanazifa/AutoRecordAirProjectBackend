from django.contrib.auth import get_user_model
from rest_framework import generics, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response

from accounts.api.permissions import CanManageStaff, CanViewPresenterDirectory
from accounts.api.serializers import MeSerializer, PresenterOptionSerializer, UserSerializer
from accounts.selectors.user_selectors import list_staff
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
