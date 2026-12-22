from django.db import transaction
from django.contrib.auth import get_user_model

User = get_user_model()


def _placeholder_username():
    """Usernames are unique, so an employee without a login gets an
    internal one. It is replaced when access is granted and is never a
    working login (the account has no usable password)."""
    import uuid

    while True:
        candidate = f"emp-{uuid.uuid4().hex[:10]}"
        if not User.objects.filter(username=candidate).exists():
            return candidate


@transaction.atomic
def register_staff_member(*, actor, data, password=None):
    """Register an employee. No login is created.

    The employee can be given system access later, as a separate step,
    by someone with ``staff.grant_access`` (grant_system_access). Any
    username or password in ``data`` is ignored on purpose.
    """
    from core.services.audit import record_audit_log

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
        username=_placeholder_username(),
        email=data.get("email") or None,
        password=None,
        first_name=data.get("first_name", ""),
        last_name=data.get("last_name", ""),
        phone_number=data.get("phone_number", ""),
        employee_id=data.get("employee_id") or None,
        employee_type=data.get("employee_type"),
        job_title=data.get("job_title", ""),
        nationality=data.get("nationality") or "ugandan",
        department_id=department.pk if department else None,
        role_id=role.pk if role else None,
        company_id=company_id,
        is_active_staff=True,
        has_system_access=False,
    )
    record_audit_log(
        actor=actor,
        action="employee.registered",
        entity="accounts.User",
        entity_id=user.pk,
        extra={"name": user.get_full_name(), "employee_id": user.employee_id},
    )
    return user


def assert_may_manage_account(*, actor, user):
    """Director, Admin and superuser accounts control the whole system, so
    only someone who may change access rights can act on them. Without this,
    a right such as staff.grant_access given to another role would let its
    holder reset an administrator's password and sign in as them."""
    from core.access import user_has_capability
    from core.constants.roles.protected_roles import PROTECTED_ROLES
    from core.exceptions import PermissionDenied

    protected = user.is_superuser or bool(user.role_id and user.role.name in PROTECTED_ROLES)
    if protected and not user_has_capability(actor, "system.manage_permissions"):
        raise PermissionDenied(message="Only the Director or an Admin can change this account.")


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
    assert_may_manage_account(actor=actor, user=user)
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


def _validate_username(username, *, exclude_pk):
    import re

    from core.exceptions import ValidationError

    username = (username or "").strip()
    if not re.fullmatch(r"[\w.@+-]{3,150}", username):
        raise ValidationError(
            message="Username must be 3 to 150 letters, digits or . @ + - _ with no spaces.",
            code="USERNAME_INVALID",
        )
    if username.lower().startswith("emp-"):
        raise ValidationError(message="Usernames starting with 'emp-' are reserved.", code="USERNAME_INVALID")
    if User.objects.filter(username__iexact=username).exclude(pk=exclude_pk).exists():
        raise ValidationError(message="That username is already taken.", code="USERNAME_TAKEN")
    return username


def _validate_password(password, user):
    from django.contrib.auth.password_validation import validate_password
    from django.core.exceptions import ValidationError as DjangoValidationError

    from core.exceptions import ValidationError

    try:
        validate_password(password or "", user)
    except DjangoValidationError as exc:
        raise ValidationError(message=" ".join(exc.messages), code="PASSWORD_INVALID")


@transaction.atomic
def grant_system_access(*, user, actor, username, password, role, permissions=None):
    """Turn an employee into a system user.

    Sets the username, password and role, and optionally personal
    rights (``permissions``: {capability code: True/False}) on top of
    the role. Only employed, active staff can be given access.
    """
    from django.utils import timezone

    from accounts.models import UserPermission
    from core.access import bump_access_version, get_capability, user_has_capability
    from core.constants.roles.protected_roles import PROTECTED_ROLES
    from core.exceptions import PermissionDenied, ValidationError
    from core.services.audit import record_audit_log

    if user.pk == actor.pk:
        raise ValidationError(message="You cannot change your own system access.", code="SELF_STATUS_CHANGE")
    if user.has_system_access:
        raise ValidationError(
            message="This employee already has system access. Use Reset password to change their password.",
            code="ACCESS_ALREADY_GRANTED",
        )
    if not (user.is_active and user.is_active_staff):
        raise ValidationError(
            message="This employee is deactivated. Activate them before giving system access.",
            code="EMPLOYEE_INACTIVE",
        )
    if role is None:
        raise ValidationError(message="Choose the role this person will have in the system.", code="ROLE_REQUIRED")
    if role.name in PROTECTED_ROLES and not user_has_capability(actor, "system.manage_permissions"):
        raise PermissionDenied(message="Only the Director or an Admin can give this role.")

    permissions = permissions or {}
    if permissions and not user_has_capability(actor, "system.manage_permissions"):
        raise PermissionDenied(message="Changing personal rights needs the right to change access rights.")
    for code in permissions:
        if get_capability(code) is None:
            raise ValidationError(message=f"Unknown right: {code}.", code="UNKNOWN_PERMISSION")

    user.username = _validate_username(username, exclude_pk=user.pk)
    _validate_password(password, user)
    user.set_password(password)
    user.role = role
    user.has_system_access = True
    user.access_granted_at = timezone.now()
    user.access_granted_by = actor
    user.save(update_fields=[
        "username", "password", "role", "has_system_access", "access_granted_at", "access_granted_by",
    ])

    for code, granted in permissions.items():
        UserPermission.objects.filter(user=user, permission_code=code, is_deleted=False).delete()
        if granted is not None:
            UserPermission.objects.create(user=user, permission_code=code, granted=bool(granted), granted_by=actor)
    if permissions:
        bump_access_version()

    record_audit_log(
        actor=actor,
        action="user.access_granted",
        entity="accounts.User",
        entity_id=user.pk,
        extra={"username": user.username, "role": role.name, "personal_rights": permissions},
    )
    return user


@transaction.atomic
def revoke_system_access(*, user, actor, reason=""):
    """Take sign-in away from a system user; they stay an employee.

    Their password is removed, every session ends and their personal
    rights are cleared. Their records and attendance are kept.
    """
    from accounts.models import UserPermission
    from core.access import bump_access_version
    from core.exceptions import PermissionDenied, ValidationError
    from core.services.audit import record_audit_log

    if user.pk == actor.pk:
        raise ValidationError(message="You cannot change your own system access.", code="SELF_STATUS_CHANGE")
    if user.is_superuser and not actor.is_superuser:
        raise PermissionDenied(message="Only a superuser can change a superuser's access.")
    assert_may_manage_account(actor=actor, user=user)
    if not user.has_system_access:
        raise ValidationError(message="This employee has no system access.", code="NO_SYSTEM_ACCESS")

    user.has_system_access = False
    user.set_unusable_password()
    user.save(update_fields=["has_system_access", "password"])
    revoked = revoke_all_sessions(user)
    cleared = UserPermission.objects.filter(user=user, is_deleted=False).delete()[0]
    if cleared:
        bump_access_version()

    record_audit_log(
        actor=actor,
        action="user.access_revoked",
        entity="accounts.User",
        entity_id=user.pk,
        extra={"username": user.username, "reason": (reason or "").strip(), "sessions_revoked": revoked},
    )
    return user


@transaction.atomic
def reset_user_password(*, user, actor, password):
    """Set a new password for a system user and end their sessions."""
    from core.exceptions import ValidationError
    from core.services.audit import record_audit_log

    assert_may_manage_account(actor=actor, user=user)
    if not user.has_system_access:
        raise ValidationError(message="Give this employee system access first.", code="NO_SYSTEM_ACCESS")
    _validate_password(password, user)
    user.set_password(password)
    user.save(update_fields=["password"])
    revoked = revoke_all_sessions(user)
    from accounts.services.sign_in_security import clear_sign_in_failures

    clear_sign_in_failures(user.username)  # a Director's reset also unlocks
    record_audit_log(
        actor=actor,
        action="user.password_reset",
        entity="accounts.User",
        entity_id=user.pk,
        extra={"username": user.username, "sessions_revoked": revoked},
    )
    return user
