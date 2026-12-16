from django.db import transaction
from django.contrib.auth import get_user_model

User = get_user_model()


@transaction.atomic
def register_staff_member(*, actor, data, password=None):
    """
    Creates a new staff member.
    Only sets fields that exist on the User model.
    """
    # Determine the company
    target_company = data.get("company_id") or data.get("company")
    if not getattr(actor, 'is_superuser', False):
        target_company = getattr(actor, 'company', None)

    # Determine foreign keys
    department = data.get("department") or data.get("department_id")
    role = data.get("role") or data.get("role_id")

    # Extract the company_id safely
    company_id = None
    if target_company:
        if hasattr(target_company, 'id'):
            company_id = target_company.id
        else:
            company_id = target_company  # already a UUID

    user = User.objects.create_user(
        username=data.get("username"),
        email=data.get("email"),
        password=password,
        first_name=data.get("first_name", ""),
        last_name=data.get("last_name", ""),
        phone_number=data.get("phone_number", ""),
        employee_id=data.get("employee_id"),
        department_id=department.pk if department else None,
        role_id=role.pk if role else None,
        company_id=company_id,
        is_active_staff=True,
    )

    return user


def revoke_all_sessions(user):
    """Blacklist every refresh token the user still holds.

    Access tokens are short-lived and are refused as soon as
    ``is_active`` is False (simplejwt checks it on every request), so
    blacklisting the refresh tokens ends every session at once.
    Returns how many tokens were revoked.
    """
    from rest_framework_simplejwt.token_blacklist.models import (
        BlacklistedToken,
        OutstandingToken,
    )

    revoked = 0
    open_tokens = OutstandingToken.objects.filter(user=user).exclude(
        pk__in=BlacklistedToken.objects.values("token_id")
    )
    for token in open_tokens:
        BlacklistedToken.objects.get_or_create(token=token)
        revoked += 1
    return revoked


@transaction.atomic
def set_user_active(*, user, active, actor, reason=""):
    """Activate or deactivate a user account.

    Deactivating blocks sign-in, ends every open session and keeps all
    history. Rules: nobody changes their own status, and only a
    superuser changes a superuser's status. Every change is audit-logged
    with the reason given.
    """
    from core.exceptions import PermissionDenied, ValidationError
    from core.services.audit import record_audit_log

    if user.pk == actor.pk:
        raise ValidationError(
            message="You cannot change your own account status.",
            code="SELF_STATUS_CHANGE",
        )
    if user.is_superuser and not actor.is_superuser:
        raise PermissionDenied(message="Only a superuser can change a superuser's status.")
    if user.is_active == active and user.is_active_staff == active:
        raise ValidationError(
            message=f"This account is already {'active' if active else 'deactivated'}.",
            code="STATUS_UNCHANGED",
        )

    user.is_active = active
    user.is_active_staff = active
    user.save(update_fields=["is_active", "is_active_staff"])

    revoked = 0 if active else revoke_all_sessions(user)

    record_audit_log(
        actor=actor,
        action="user.reactivated" if active else "user.deactivated",
        entity="accounts.User",
        entity_id=user.pk,
        extra={
            "username": user.username,
            "reason": (reason or "").strip(),
            "sessions_revoked": revoked,
        },
    )
    return user
