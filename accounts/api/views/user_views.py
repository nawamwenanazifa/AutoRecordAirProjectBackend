from django.contrib.auth import get_user_model
from rest_framework import generics, permissions

from accounts.api.permissions import CanManageStaff
from accounts.api.serializers import MeSerializer, UserSerializer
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