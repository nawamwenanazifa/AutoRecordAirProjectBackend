"""A registered client creates or resets a password, without signing in.

POST /api/v1/auth/client-access/           {name, phone_number} -> texts a code
POST /api/v1/auth/client-access/confirm/   {phone_number, code, password}
"""
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from clients.services.client_access_service import CODE_MINUTES, request_access_code, set_password_with_code

CODE_SENT = (
    "If this name and phone number match a registered client, we have sent a code to that phone. "
    f"It works for {CODE_MINUTES} minutes."
)


class _RequestSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=200)
    phone_number = serializers.CharField(max_length=30)


class _ConfirmSerializer(serializers.Serializer):
    phone_number = serializers.CharField(max_length=30)
    code = serializers.CharField(max_length=10)
    password = serializers.CharField(max_length=128, trim_whitespace=False)


class _Public(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"


class ClientAccessRequestView(_Public):
    def post(self, request):
        s = _RequestSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        request_access_code(**s.validated_data)
        return Response({"detail": CODE_SENT})


class ClientAccessConfirmView(_Public):
    def post(self, request):
        s = _ConfirmSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        login = set_password_with_code(**s.validated_data)
        return Response({"detail": "Your password is ready. You can sign in now.", "username": login.username})
