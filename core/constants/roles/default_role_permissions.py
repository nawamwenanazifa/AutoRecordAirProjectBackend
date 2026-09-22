"""
core/constants/roles/default_role_permissions.py

Default RBAC flags per role (spec section 4: View/Create/Update/
Approve/Delete/Report). Consumed by accounts' seed_roles management
command - adjust here and re-run that command, don't hand-edit rows
in the admin for a fleet-wide policy change.

Note Accountant deliberately has can_approve False - the spec gives
Accountant execution authority (recording that a Director-authorized
payment was paid), never approval authority. Accountant also has
can_create False - Accountant doesn't originate requisitions or
payments, only executes ones already authorized elsewhere.
"""
from core.constants.roles.roles import (
    ACCOUNTANT,
    ADMIN,
    DIRECTOR,
    FINANCE,
    PRESENTER,
    PROGRAMS_DIRECTOR,
    RECEPTION,
    STATION_MANAGER,
)

DEFAULT_ROLE_PERMISSIONS = {
    RECEPTION: dict(can_view=True, can_create=True, can_update=True, can_approve=False, can_delete=False, can_report=False),
    FINANCE: dict(can_view=True, can_create=True, can_update=True, can_approve=False, can_delete=False, can_report=True),
    ACCOUNTANT: dict(can_view=True, can_create=False, can_update=True, can_approve=False, can_delete=False, can_report=True),
    PROGRAMS_DIRECTOR: dict(can_view=True, can_create=True, can_update=True, can_approve=True, can_delete=False, can_report=True),
    PRESENTER: dict(can_view=True, can_create=False, can_update=False, can_approve=False, can_delete=False, can_report=False),
    STATION_MANAGER: dict(can_view=True, can_create=True, can_update=True, can_approve=True, can_delete=True, can_report=True),
    DIRECTOR: dict(can_view=True, can_create=False, can_update=False, can_approve=True, can_delete=False, can_report=True),
    ADMIN: dict(can_view=True, can_create=True, can_update=True, can_approve=True, can_delete=True, can_report=True),
}

__all__ = ["DEFAULT_ROLE_PERMISSIONS"]