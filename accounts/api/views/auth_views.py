"""accounts/api/views/auth_views.py — sign-in, token refresh, sign-out.

The only endpoints anyone can reach without a token. All three are
rate-limited per client address, so the login form cannot be used to
guess passwords: sign-in under the "auth" scope, refresh and sign-out
under the looser "token" scope (the app refreshes in the background).
"""
from django.contrib.auth import get_user_model
from rest_framework import exceptions
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer, TokenObtainSerializer
from rest_framework_simplejwt.settings import api_settings as jwt_settings
from django.contrib.auth.models import update_last_login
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
from accounts.api.token_cookie import clear_refresh_cookie, move_refresh_to_cookie, refresh_from_request
from accounts.services import two_factor
from core.exceptions import AuthenticationError
from core.middleware import log_staff_activity
from core.validators.contacts import normalize_phone
from hr.services import clock_in_on_login, clock_out_on_logout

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
        from clients.services.client_access_service import usernames_for_phone

        typed = attrs.get(self.username_field)
        # Clients may sign in with their registered phone number. However it
        # is written, wrong passwords count against that one number.
        by_phone = usernames_for_phone(typed)
        username = normalize_phone(typed) if by_phone else typed
        # A locked username is refused before the password is even
        # checked, so guessing cannot continue during the lock.
        minutes = lockout_minutes_left(username)
        if minutes:
            raise _locked_error(minutes)
        try:
            # Password check only; tokens are issued below, or after the
            # second step when two-step sign-in is on.
            self._check_password(attrs, by_phone)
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
        if two_factor.two_factor_enabled(self.user):
            return {"two_factor_required": True, "challenge": two_factor.make_challenge(self.user)}
        return sign_in(self.user, self.context["request"])

    def _check_password(self, attrs, by_phone):
        if not by_phone:
            TokenObtainSerializer.validate(self, attrs)
            return
        matched, failure = [], None
        # The typed text itself, too: it may also be somebody's username.
        for name in dict.fromkeys([*by_phone, attrs[self.username_field]]):
            try:
                TokenObtainSerializer.validate(self, {**attrs, self.username_field: name})
                matched.append(self.user)
            except exceptions.AuthenticationFailed as exc:
                failure = exc
        if not matched:
            raise failure
        # Two logins of one client show the same records: either will do.
        if len({user.client_id for user in matched}) > 1:
            raise AuthenticationError(
                message="More than one account uses this phone number. Sign in with your username instead.",
                code="PHONE_NOT_UNIQUE",
            )
        self.user = matched[0]


def sign_in(user, request):
    """A completed sign-in: tokens, and staff are clocked in."""
    tokens = issue_tokens(user)
    clock_in_on_login(user)
    log_staff_activity(request, user, "Signed in")
    return tokens


def issue_tokens(user):
    refresh = RefreshToken.for_user(user)
    if jwt_settings.UPDATE_LAST_LOGIN:
        update_last_login(None, user)
    return {"refresh": str(refresh), "access": str(refresh.access_token)}


class TwoFactorLoginSerializer(serializers.Serializer):
    challenge = serializers.CharField(max_length=512)
    code = serializers.CharField(max_length=32)


class TwoFactorLoginView(APIView):
    """Second sign-in step: the code from the authenticator app (or a
    recovery code) for the challenge the password step returned."""
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        s = TwoFactorLoginSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = two_factor.user_from_challenge(s.validated_data["challenge"])
        if user is None:
            raise AuthenticationError(
                message="This sign-in has expired. Enter your username and password again.",
                code="TWO_FACTOR_CHALLENGE_EXPIRED",
            )
        minutes = lockout_minutes_left(user.username)
        if minutes:
            raise _locked_error(minutes)
        if not two_factor.verify_code(user, s.validated_data["code"]):
            if record_failed_sign_in(user.username):
                raise _locked_error(lockout_minutes_left(user.username))
            raise AuthenticationError(message="That code is not right. Try the newest code.", code="TWO_FACTOR_CODE_WRONG")
        clear_sign_in_failures(user.username)
        return move_refresh_to_cookie(Response(sign_in(user, request), status=status.HTTP_200_OK))


class _AuthThrottled:
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"


class LoginView(_AuthThrottled, TokenObtainPairView):
    serializer_class = LoginSerializer

    def finalize_response(self, request, response, *args, **kwargs):
        move_refresh_to_cookie(response)
        return super().finalize_response(request, response, *args, **kwargs)


class _TokenThrottled:
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "token"


class RefreshView(_TokenThrottled, TokenRefreshView):
    """New access token from the refresh cookie (or a body ``refresh``).
    Refresh tokens rotate: the cookie is replaced each time."""

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data={"refresh": refresh_from_request(request) or ""})
        try:
            serializer.is_valid(raise_exception=True)
        except Exception:
            raise AuthenticationError(message="Your session has ended. Sign in again.", code="SESSION_ENDED")
        return move_refresh_to_cookie(Response(serializer.validated_data, status=status.HTTP_200_OK))


class LogoutView(_TokenThrottled, TokenBlacklistView):
    """Clock staff out, revoke the refresh token and drop the cookie.
    Always succeeds, so signing out never gets stuck on an already-dead
    session. ``clocked_out_at`` is the clock-out time, or null."""

    def post(self, request, *args, **kwargs):
        token = refresh_from_request(request)
        user = self._session_user(token)
        att = clock_out_on_logout(user) if user is not None else None
        if user is not None:
            log_staff_activity(request, user, "Signed out")
        if token:
            serializer = self.get_serializer(data={"refresh": token})
            try:
                serializer.is_valid(raise_exception=True)
            except Exception:  # noqa: BLE001 - already invalid is fine
                pass
        body = {"clocked_out_at": att.check_out.strftime("%H:%M") if att else None}
        return clear_refresh_cookie(Response(body, status=status.HTTP_200_OK))

    @staticmethod
    def _session_user(token):
        """Whose session this is. Only a live refresh token counts, so an
        already signed-out one cannot clock anybody out."""
        if not token:
            return None
        try:
            user_id = RefreshToken(token)[jwt_settings.USER_ID_CLAIM]
        except (TokenError, KeyError):
            return None
        return User.objects.select_related("role").filter(**{jwt_settings.USER_ID_FIELD: user_id}).first()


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
        return move_refresh_to_cookie(
            Response({"detail": "Password changed.", **issue_tokens(user)}, status=status.HTTP_200_OK)
        )


# --------------------------------------------------------- two-step sign-in

class _CodeSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=32)


class _DisableSerializer(_CodeSerializer):
    password = serializers.CharField(max_length=128, trim_whitespace=False)


class TwoFactorStatusView(APIView):
    """GET — is two-step sign-in on, must this user have it, codes left."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        u = request.user
        return Response({
            "enabled": two_factor.two_factor_enabled(u),
            "required": two_factor.two_factor_required(u),
            "recovery_codes_left": two_factor.recovery_codes_left(u),
        })


class TwoFactorSetupView(_AuthThrottled, APIView):
    """POST — start set-up: a new secret, its otpauth link and a QR code."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        return Response(two_factor.start_setup(request.user), status=status.HTTP_200_OK)


class TwoFactorConfirmView(_AuthThrottled, APIView):
    """POST {code} — finish set-up. Returns recovery codes (shown once)
    and fresh tokens; every other session is signed out."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        s = _CodeSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        codes = two_factor.confirm_setup(request.user, s.validated_data["code"])
        return move_refresh_to_cookie(
            Response({"recovery_codes": codes, **issue_tokens(request.user)}, status=status.HTTP_200_OK)
        )


class TwoFactorRecoveryCodesView(_AuthThrottled, APIView):
    """POST {code} — replace all recovery codes with new ones."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        s = _CodeSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        return Response({"recovery_codes": two_factor.regenerate_recovery_codes(request.user, s.validated_data["code"])})


class TwoFactorDisableView(_AuthThrottled, APIView):
    """POST {password, code} — turn it off, if your role allows."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        s = _DisableSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        two_factor.disable_own(request.user, **s.validated_data)
        return Response({"detail": "Two-step sign-in is off."})
