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
from core.exceptions import AuthenticationError
from rest_framework_simplejwt.views import TokenBlacklistView, TokenObtainPairView, TokenRefreshView

User = get_user_model()

DEACTIVATED_MESSAGE = "This account has been deactivated. Contact the Director to have it reactivated."


class LoginSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        try:
            return super().validate(attrs)
        except exceptions.AuthenticationFailed:
            # Say why only when the password was right, so the message
            # tells nobody which usernames exist.
            username = attrs.get(self.username_field)
            user = User.objects.filter(**{self.username_field: username}).first()
            if user is not None and not user.is_active and user.check_password(attrs.get("password", "")):
                raise AuthenticationError(message=DEACTIVATED_MESSAGE, code="ACCOUNT_DEACTIVATED")
            raise AuthenticationError(message="Incorrect username or password.", code="INVALID_CREDENTIALS")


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
