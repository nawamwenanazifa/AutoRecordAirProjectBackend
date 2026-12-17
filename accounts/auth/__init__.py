"""accounts/auth — only system users can sign in or use a token.

An employee record without ``has_system_access`` (see accounts.User) is
refused at every door: password sign-in (SystemUserBackend) and every
request that carries a token (SystemUserJWTAuthentication), so revoking
access takes effect on the next request, not when the token expires.
"""
from django.contrib.auth.backends import ModelBackend
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import AuthenticationFailed

# What a user who must set up two-step sign-in may still reach before
# doing so: who am I, the set-up itself, and signing out.
TWO_FACTOR_SETUP_PATHS = (
    "/api/v1/auth/me/",
    "/api/v1/auth/2fa/",
    "/api/v1/auth/logout/",
)


def _setup_required():
    from core.exceptions import PermissionDenied

    return PermissionDenied(
        message="Your role must use two-step sign-in. Set it up to continue.",
        code="TWO_FACTOR_SETUP_REQUIRED",
    )


class SystemUserBackend(ModelBackend):
    def user_can_authenticate(self, user):
        return super().user_can_authenticate(user) and bool(
            getattr(user, "has_system_access", False) or getattr(user, "is_superuser", False)
        )


class SystemUserJWTAuthentication(JWTAuthentication):
    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        if not (getattr(user, "has_system_access", False) or getattr(user, "is_superuser", False)):
            raise AuthenticationFailed("This person does not have system access.", code="no_system_access")
        return user

    def authenticate(self, request):
        result = super().authenticate(request)
        if result is not None:
            from accounts.services.two_factor import setup_pending

            path = request.path
            if setup_pending(result[0]) and not path.startswith(TWO_FACTOR_SETUP_PATHS):
                raise _setup_required()
        return result
