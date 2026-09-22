"""accounts/services/user_service.py - business logic for staff
registration (spec section 2.D), kept out of serializers/views so the
same rule (role must be assignable by the acting user) applies
whether it's called from the API, the admin, or a management command."""
from django.contrib.auth import get_user_model

from accounts.exceptions import RoleNotAssignableError
from core.constants.roles.assignable_roles import get_assignable_roles

User = get_user_model()


def register_staff_member(*, actor, data: dict, password: str | None = None):
    role = data.get("role")
    if role is not None and actor.role_id and role.name not in get_assignable_roles(actor.role.name) and not actor.is_superuser:
        raise RoleNotAssignableError(extra={"role": role.name})

    user = User(**{k: v for k, v in data.items() if k != "password"})
    user.set_password(password or User.objects.make_random_password())
    user.save()
    return user