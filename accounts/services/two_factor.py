"""accounts/services/two_factor.py — two-step sign-in with an
authenticator app.

Who must use it: superusers and the roles in
``settings.TWO_FACTOR_REQUIRED_ROLES`` (Director, Station Manager,
Admin, Finance, Accountant, HR by default). Anyone else may turn it on.

Sign-in with 2FA on:
  1. POST auth/login/ {username, password} -> {two_factor_required, challenge}
  2. POST auth/login/2fa/ {challenge, code}  -> {access, refresh}
The challenge is a signed, five-minute ticket naming the user; it is
useless without a code. Wrong codes count toward the account lockout.

A user who must use 2FA but has not set it up yet can sign in, but
every API call other than setting it up is refused until they do
(see accounts.auth.SystemUserJWTAuthentication).
"""
from __future__ import annotations

import io
import secrets
import time

import pyotp
import segno
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password, make_password
from django.core import signing
from django.db import transaction
from django.utils import timezone

from accounts.models import TwoFactorDevice, TwoFactorRecoveryCode

CHALLENGE_SALT = "accounts.two_factor.challenge"
CHALLENGE_MAX_AGE = 300
RECOVERY_CODE_COUNT = 10
ISSUER = "AutoRecords Air"


# ------------------------------------------------------------- policy

def two_factor_required(user):
    if not getattr(user, "is_authenticated", False):
        return False
    if user.is_superuser:
        return True
    roles = set(getattr(settings, "TWO_FACTOR_REQUIRED_ROLES", ()))
    role = getattr(getattr(user, "role", None), "name", None)
    return bool(role and role in roles)


def two_factor_enabled(user):
    return TwoFactorDevice.objects.filter(user=user, confirmed_at__isnull=False).exists()


def setup_pending(user):
    """True when this user must use 2FA and has not set it up yet."""
    return two_factor_required(user) and not two_factor_enabled(user)


# --------------------------------------------------------------- codes

def _totp(device):
    return pyotp.TOTP(device.secret)


def _verify_totp(device, code):
    """Accept the current code or one 30 s step either side, once."""
    code = "".join(ch for ch in str(code or "") if ch.isdigit())
    if len(code) != 6:
        return False
    totp = _totp(device)
    now_step = int(time.time()) // totp.interval
    for step in (now_step, now_step - 1, now_step + 1):
        if device.last_used_step is not None and step <= device.last_used_step:
            continue
        if secrets.compare_digest(totp.at(step * totp.interval), code):
            device.last_used_step = step
            device.save(update_fields=["last_used_step"])
            return True
    return False


def _normalise_recovery(code):
    return "".join(ch for ch in str(code or "").upper() if ch.isalnum())


def _use_recovery_code(user, code):
    raw = _normalise_recovery(code)
    if len(raw) != 10:
        return False
    for row in TwoFactorRecoveryCode.objects.select_for_update().filter(user=user, used_at__isnull=True):
        if check_password(raw, row.code_hash):
            row.used_at = timezone.now()
            row.save(update_fields=["used_at"])
            return True
    return False


@transaction.atomic
def verify_code(user, code):
    """Check an authenticator code, or else a one-time recovery code."""
    device = TwoFactorDevice.objects.select_for_update().filter(user=user, confirmed_at__isnull=False).first()
    if device is None:
        return False
    return _verify_totp(device, code) or _use_recovery_code(user, code)


def _new_recovery_codes(user):
    TwoFactorRecoveryCode.objects.filter(user=user).delete()
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    codes = []
    for _ in range(RECOVERY_CODE_COUNT):
        raw = "".join(secrets.choice(alphabet) for _ in range(10))
        codes.append(f"{raw[:5]}-{raw[5:]}")
        TwoFactorRecoveryCode.objects.create(user=user, code_hash=make_password(raw))
    return codes


def recovery_codes_left(user):
    return TwoFactorRecoveryCode.objects.filter(user=user, used_at__isnull=True).count()


# ------------------------------------------------------------- setup

def _qr_svg(uri):
    buf = io.BytesIO()
    segno.make(uri, error="m").save(buf, kind="svg", scale=5, border=2, xmldecl=False, svgns=True)
    return buf.getvalue().decode()


@transaction.atomic
def start_setup(user):
    """Create (or replace) an unconfirmed device and return what the
    user needs to add it to their app."""
    from core.exceptions import ConflictError

    if two_factor_enabled(user):
        raise ConflictError(message="Two-step sign-in is already on.", code="TWO_FACTOR_ALREADY_ON")
    secret = pyotp.random_base32()
    TwoFactorDevice.objects.update_or_create(
        user=user, defaults={"secret": secret, "confirmed_at": None, "last_used_step": None},
    )
    uri = pyotp.TOTP(secret).provisioning_uri(name=user.username, issuer_name=ISSUER)
    return {"secret": secret, "otpauth_url": uri, "qr_svg": _qr_svg(uri)}


@transaction.atomic
def confirm_setup(user, code):
    """Turn 2FA on once the first code checks out; end other sessions
    and return the recovery codes (shown once)."""
    from accounts.services.user_service import revoke_all_sessions
    from core.exceptions import ValidationError
    from core.services.audit import record_audit_log

    device = TwoFactorDevice.objects.select_for_update().filter(user=user, confirmed_at__isnull=True).first()
    if device is None:
        raise ValidationError(message="Start the set-up again.", code="TWO_FACTOR_NOT_STARTED")
    if not _verify_totp(device, code):
        raise ValidationError(
            message="That code is not right. Check the time on your phone and try the newest code.",
            code="TWO_FACTOR_CODE_WRONG",
        )
    device.confirmed_at = timezone.now()
    device.save(update_fields=["confirmed_at"])
    codes = _new_recovery_codes(user)
    revoked = revoke_all_sessions(user)
    record_audit_log(
        actor=user, action="auth.two_factor_enabled", entity="accounts.User", entity_id=user.pk,
        extra={"username": user.username, "sessions_revoked": revoked},
    )
    return codes


@transaction.atomic
def regenerate_recovery_codes(user, code):
    from core.exceptions import ValidationError
    from core.services.audit import record_audit_log

    if not verify_code(user, code):
        raise ValidationError(message="That code is not right.", code="TWO_FACTOR_CODE_WRONG")
    codes = _new_recovery_codes(user)
    record_audit_log(
        actor=user, action="auth.two_factor_recovery_codes_renewed", entity="accounts.User",
        entity_id=user.pk, extra={"username": user.username},
    )
    return codes


@transaction.atomic
def disable_own(user, *, password, code):
    """Turn 2FA off for yourself — only if your role does not need it."""
    from core.exceptions import PermissionDenied, ValidationError
    from core.services.audit import record_audit_log

    if two_factor_required(user):
        raise PermissionDenied(
            message="Your role must use two-step sign-in. Ask the Director to reset it if you lost your phone.",
            code="TWO_FACTOR_REQUIRED",
        )
    if not user.check_password(password or ""):
        raise ValidationError(message="Your password is not correct.", code="CURRENT_PASSWORD_WRONG")
    if not verify_code(user, code):
        raise ValidationError(message="That code is not right.", code="TWO_FACTOR_CODE_WRONG")
    _remove(user)
    record_audit_log(
        actor=user, action="auth.two_factor_disabled", entity="accounts.User", entity_id=user.pk,
        extra={"username": user.username},
    )


@transaction.atomic
def reset_for_user(*, user, actor):
    """Director/Admin: clear someone's 2FA (lost phone). They set it up
    again at their next sign-in if their role needs it."""
    from accounts.services.user_service import assert_may_manage_account, revoke_all_sessions
    from core.services.audit import record_audit_log

    assert_may_manage_account(actor=actor, user=user)
    _remove(user)
    revoked = revoke_all_sessions(user)
    record_audit_log(
        actor=actor, action="user.two_factor_reset", entity="accounts.User", entity_id=user.pk,
        extra={"username": user.username, "sessions_revoked": revoked},
    )


def _remove(user):
    TwoFactorDevice.objects.filter(user=user).delete()
    TwoFactorRecoveryCode.objects.filter(user=user).delete()


# --------------------------------------------------------- challenge

def make_challenge(user):
    return signing.dumps({"uid": user.pk}, salt=CHALLENGE_SALT)


def user_from_challenge(challenge):
    try:
        data = signing.loads(challenge or "", salt=CHALLENGE_SALT, max_age=CHALLENGE_MAX_AGE)
    except signing.BadSignature:  # includes SignatureExpired
        return None
    return get_user_model().objects.filter(pk=data.get("uid"), is_active=True).first()
