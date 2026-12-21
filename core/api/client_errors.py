"""
POST /api/v1/client-errors/ — the browser app reports its own crashes.

Server errors already reach the logs and Sentry; a page that breaks in a
person's browser did not. The web app sends a short report here and we
log it at ERROR level, so it lands in the same log file and, when
SENTRY_DSN is set, in Sentry too.

Anyone may post (a crash can happen before sign-in), so the body is
size-capped, treated as plain text and rate-limited per address. The
fields are what the browser says; they are for diagnosis, not proof.
"""
import logging

from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

logger = logging.getLogger("client_errors")


class ClientErrorSerializer(serializers.Serializer):
    message = serializers.CharField(max_length=1000, trim_whitespace=True)
    stack = serializers.CharField(max_length=8000, required=False, allow_blank=True, default="")
    component_stack = serializers.CharField(max_length=4000, required=False, allow_blank=True, default="")
    url = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
    user_id = serializers.IntegerField(required=False, allow_null=True, default=None)
    release = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")


class ClientErrorView(APIView):
    # No authentication: an expired or missing token must not stop a report,
    # and the two-step set-up gate must not either.
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "client_errors"

    def post(self, request):
        s = ClientErrorSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        agent = request.META.get("HTTP_USER_AGENT", "")[:300]
        logger.error(
            "Browser error | %s | url=%s | user_id=%s | release=%s | agent=%s\n%s\n%s",
            d["message"], d["url"], d["user_id"], d["release"], agent, d["stack"], d["component_stack"],
        )
        return Response(status=status.HTTP_204_NO_CONTENT)
