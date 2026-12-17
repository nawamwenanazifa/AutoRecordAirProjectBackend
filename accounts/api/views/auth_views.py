"""accounts/api/views/auth_views.py — sign-in, token refresh, sign-out.

The only endpoints anyone can reach without a token. All three are
rate-limited per client address, so the login form cannot be used to
guess passwords: sign-in under the "auth" scope, refresh and sign-out
under the looser "token" scope (the app refreshes in the background).
"""
from django.contrib.auth import get_user_model
from rest_framework import exceptions
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenBlacklistView, TokenObtainPairView, TokenRefreshView

from accounts.services.sign_in_security import (
    change_own_password,
    clear_sign_in_failures,
    confirm_password_reset,
    lockout_minutes_left,
    record_failed_sign_in,
    request_password_reset,
)
from core.exceptions import AuthenticationError

User = get_user_model()

DEACTIVATED_MESSAGE = "This account has been deactivated. Contact the Director to have it reactivated."


def _locked_error(minutes):
    unit = "minute" if minutes == 1 else "minutes"
    return AuthenticationError(
        message=f"Too many wrong passwords. Try again in {minutes} {unit}, or use \"Forgot password\".",
        code="ACCOUNT_LOCKED",
    )


class LoginSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        username = attrs.get(self.username_field)
        # A locked username is refused before the password is even
        # checked, so guessing cannot continue during the lock.
        minutes = lockout_minutes_left(username)
        if minutes:
            raise _locked_error(minutes)
        try:
            data = super().validate(attrs)
        except exceptions.AuthenticationFailed:
            # Say why only when the password was right, so the message
            # tells nobody which usernames exist.
            user = User.objects.filter(**{self.username_field: username}).first()
            if user is not None and not user.is_active and user.check_password(attrs.get("password", "")):
                raise AuthenticationError(message=DEACTIVATED_MESSAGE, code="ACCOUNT_DEACTIVATED")
            if record_failed_sign_in(username):
                raise _locked_error(lockout_minutes_left(username))
            raise AuthenticationError(message="Incorrect username or password.", code="INVALID_CREDENTIALS")
        clear_sign_in_failures(username)
        return data


class _AuthThrottled:
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"


class LoginView(_AuthThrottled, TokenObtainPairView):
    serializer_class = LoginSerializer


class _TokenThrottled:
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "token"


class RefreshView(_TokenThrottled, TokenRefreshView):
    pass


class LogoutView(_TokenThrottled, TokenBlacklistView):
    pass


# ------------------------------------------------------------ passwords

RESET_REQUESTED_MESSAGE = (
    "If that email belongs to an account, a reset link is on its way. "
    "It works once and expires soon."
)


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField(max_length=64)
    token = serializers.CharField(max_length=128)
    password = serializers.CharField(max_length=128, trim_whitespace=False)


class PasswordChangeSerializer(serializers.Serializer):
    current_password = serializers.CharField(max_length=128, trim_whitespace=False)
    new_password = serializers.CharField(max_length=128, trim_whitespace=False)


class PasswordResetRequestView(_AuthThrottled, APIView):
    """POST {"email"} — always the same answer, known address or not."""
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        s = PasswordResetRequestSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        request_password_reset(s.validated_data["email"])
        return Response({"detail": RESET_REQUESTED_MESSAGE}, status=status.HTTP_200_OK)


class PasswordResetConfirmView(_AuthThrottled, APIView):
    """POST {"uid", "token", "password"} from the emailed link."""
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        s = PasswordResetConfirmSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        confirm_password_reset(**s.validated_data)
        return Response({"detail": "Password changed. Sign in with your new password."}, status=status.HTTP_200_OK)


class PasswordChangeView(_AuthThrottled, APIView):
    """POST {"current_password", "new_password"} — signed-in user.

    Every other session ends; this one gets a fresh token pair.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        s = PasswordChangeSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = change_own_password(user=request.user, **s.validated_data)
        refresh = RefreshToken.for_user(user)
        return Response(
            {"detail": "Password changed.", "refresh": str(refresh), "access": str(refresh.access_token)},
            status=status.HTTP_200_OK,
        )
