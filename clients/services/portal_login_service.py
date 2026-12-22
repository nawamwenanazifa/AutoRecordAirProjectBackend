"""clients/services/portal_login_service.py - logins for clients.

Staff create a login on the client's page and hand it over. The login has the
``client`` role, is tied to that one client, and is not a staff member: no
attendance, payroll or staff lists. Every change is in the audit trail of
both the client and the account.
"""
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from accounts.models import Role
from accounts.services import reset_user_password, revoke_system_access
from accounts.services.user_service import _validate_password, _validate_username
from clients.models import Client
from clients.services.client_service import CLIENT_ENTITY
from core.constants.roles import CLIENT
from core.services.audit import record_audit_log

User = get_user_model()

_ROLE_FLAGS = {
    "can_view": True, "can_create": False, "can_update": False,
    "can_approve": False, "can_delete": False, "can_report": False,
}


def list_portal_logins(client: Client):
    return User.objects.filter(client=client, role__name=CLIENT).order_by("username")


def _audit(client, user, actor, event, **extra):
    record_audit_log(
        actor=actor, action=f"client.{event}", entity=CLIENT_ENTITY, entity_id=client.pk,
        extra={"client": client.display_name, "client_code": client.client_code,
               "username": user.username, **extra},
    )


def _reusable_login(client, username):
    """A client login by this name that may be (re)used for ``client``: one
    never tied to a client, or this client's own after it was turned off."""
    user = User.objects.filter(username__iexact=(username or "").strip(), role__name=CLIENT).first()
    if user is None or user.is_superuser:
        return None
    if user.client_id is None or (user.client_id == client.pk and not user.has_system_access):
        return user
    return None


@transaction.atomic
def create_portal_login(*, client: Client, actor, username, password):
    role, _ = Role.objects.get_or_create(name=CLIENT, defaults=_ROLE_FLAGS)
    user = _reusable_login(client, username) or User()
    user.username = _validate_username(username, exclude_pk=user.pk)
    if not user.pk:
        # The password-reset link goes to this address, so it is the client's own.
        if client.email and not User.objects.filter(email__iexact=client.email).exists():
            user.email = client.email
        user.first_name = (client.first_name or client.contact_person or client.company_name)[:150]
        user.last_name = client.last_name
        user.phone_number = client.phone_number
    user.role = role
    user.client = client
    user.is_active = True
    user.is_active_staff = False
    user.has_system_access = True
    user.access_granted_at = timezone.now()
    user.access_granted_by = actor
    _validate_password(password, user)
    user.set_password(password)
    user.save()
    _audit(client, user, actor, "login_created")
    return user


@transaction.atomic
def reset_portal_password(*, client: Client, user, actor, password):
    reset_user_password(user=user, actor=actor, password=password)
    _audit(client, user, actor, "login_password_reset")
    return user


@transaction.atomic
def remove_portal_login(*, client: Client, user, actor, reason=""):
    revoke_system_access(user=user, actor=actor, reason=reason)
    _audit(client, user, actor, "login_removed", reason=reason)
    return user
