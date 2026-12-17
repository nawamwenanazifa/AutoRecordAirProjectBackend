"""accounts/services/sign_in_security.py — account lockout and
self-service password reset.

Lockout: after ``LOGIN_LOCKOUT_THRESHOLD`` wrong passwords for one
username within ``LOGIN_LOCKOUT_MINUTES``, that username is refused for
``LOGIN_LOCKOUT_MINUTES`` even with the right password. A successful
sign-in, a password reset or a Director's reset clears the count.

Password reset: a signed, single-use link (Django's token generator,
invalidated as soon as the password changes) is emailed to the
address on file. The request endpoint answers the same whether or not
the address is known.
"""
from __future__ import annotations

import logging
import math
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

from accounts.models import SignInLockout

logger = logging.getLogger("accounts.security")


def _threshold():
    return int(getattr(settings, "LOGIN_LOCKOUT_THRESHOLD", 5))


def _window():
    return timedelta(minutes=int(getattr(settings, "LOGIN_LOCKOUT_MINUTES", 15)))


def _key(username):
    return (username or "").strip().lower()[:150]


# ---------------------------------------------------------------- lockout

def lockout_minutes_left(username):
    """Whole minutes until ``username`` may try again, or 0 if not locked."""
    row = SignInLockout.objects.filter(username=_key(username)).only("locked_until").first()
    if not row or not row.locked_until:
        return 0
    left = (row.locked_until - timezone.now()).total_seconds()
    return math.ceil(left / 60) if left > 0 else 0


@transaction.atomic
def record_failed_sign_in(username):
    """Count a wrong password; lock the username when the limit is hit.

    Returns True when this failure locked the account.
    """
    from core.services.audit import record_audit_log

    key = _key(username)
    if not key:
        return False
    now = timezone.now()
    row, _ = SignInLockout.objects.select_for_update().get_or_create(username=key)
    if row.first_failure_at is None or now - row.first_failure_at > _window():
        row.failures = 0
        row.first_failure_at = now
    row.failures += 1
    locked = row.failures >= _threshold()
    if locked:
        row.locked_until = now + _window()
        row.failures = 0
        row.first_failure_at = None
    row.save()
    if locked:
        user = get_user_model().objects.filter(username__iexact=key).first()
        record_audit_log(
            actor=None,
            action="auth.account_locked",
            entity="accounts.User",
            entity_id=getattr(user, "pk", "") or "",
            extra={"username": key, "minutes": int(_window().total_seconds() // 60)},
        )
    return locked


def clear_sign_in_failures(username):
    SignInLockout.objects.filter(username=_key(username)).delete()


# --------------------------------------------------------- password reset

def _reset_candidates(email):
    User = get_user_model()
    return User.objects.filter(email__iexact=(email or "").strip(), is_active=True).filter(
        Q(has_system_access=True) | Q(is_superuser=True)
    )


def request_password_reset(email):
    """Email a reset link to the system user with this address, if any.

    Says nothing about whether the address exists.
    """
    from core.services.audit import record_audit_log

    base = getattr(settings, "FRONTEND_URL", "").rstrip("/")
    for user in _reset_candidates(email)[:1]:
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        token = default_token_generator.make_token(user)
        link = f"{base}/reset-password?uid={uid}&token={token}"
        minutes = int(getattr(settings, "PASSWORD_RESET_TIMEOUT", 3600)) // 60
        try:
            send_mail(
                subject="Reset your AutoRecords Air password",
                message=(
                    f"Hello {user.get_full_name() or user.username},\n\n"
                    "Someone asked to reset the password for your AutoRecords Air account. "
                    f"Use this link within {minutes} minutes to choose a new one:\n\n{link}\n\n"
                    "If you did not ask for this, ignore this email; your password stays as it is."
                ),
                from_email=None,
                recipient_list=[user.email],
            )
        except Exception:  # noqa: BLE001 - never tell the caller; log for the admin
            logger.exception("Password reset email to user %s failed", user.pk)
        record_audit_log(
            actor=None,
            action="auth.password_reset_requested",
            entity="accounts.User",
            entity_id=user.pk,
            extra={"username": user.username},
        )


def _user_from_uid(uid):
    User = get_user_model()
    try:
        pk = force_str(urlsafe_base64_decode(uid or ""))
        return User.objects.get(pk=pk)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        return None


@transaction.atomic
def confirm_password_reset(*, uid, token, password):
    """Set a new password from an emailed link and end every session."""
    from accounts.services.user_service import _validate_password, revoke_all_sessions
    from core.exceptions import ValidationError
    from core.services.audit import record_audit_log

    user = _user_from_uid(uid)
    if (
        user is None
        or not user.is_active
        or not (user.has_system_access or user.is_superuser)
        or not default_token_generator.check_token(user, token)
    ):
        raise ValidationError(
            message="This reset link is invalid or has expired. Ask for a new one.",
            code="RESET_LINK_INVALID",
        )
    _validate_password(password, user)
    user.set_password(password)
    user.save(update_fields=["password"])
    revoked = revoke_all_sessions(user)
    clear_sign_in_failures(user.username)
    record_audit_log(
        actor=None,
        action="auth.password_reset_completed",
        entity="accounts.User",
        entity_id=user.pk,
        extra={"username": user.username, "sessions_revoked": revoked},
    )
    return user


@transaction.atomic
def change_own_password(*, user, current_password, new_password):
    """A signed-in user changes their password; other sessions end."""
    from accounts.services.user_service import _validate_password, revoke_all_sessions
    from core.exceptions import ValidationError
    from core.services.audit import record_audit_log

    if not user.check_password(current_password or ""):
        raise ValidationError(message="Your current password is not correct.", code="CURRENT_PASSWORD_WRONG")
    _validate_password(new_password, user)
    user.set_password(new_password)
    user.save(update_fields=["password"])
    revoked = revoke_all_sessions(user)
    record_audit_log(
        actor=user,
        action="auth.password_changed",
        entity="accounts.User",
        entity_id=user.pk,
        extra={"username": user.username, "sessions_revoked": revoked},
    )
    return user
