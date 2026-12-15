"""core/constants/roles/default_role_permissions.py — default RBAC flags per role."""
from core.constants.roles.roles import (
    ACCOUNTANT,
    ADMIN,
    BROADCAST_ENGINEER,
    DIRECTOR,
    FINANCE,
    FINANCE_MANAGER,
    HR_OFFICER,
    MARKETING_OFFICER,
    NEWS_EDITOR,
    PRESENTER,
    PRODUCER,
    PRODUCTION_MANAGER,
    PROGRAMS_DIRECTOR,
    RECEPTION,
    REPORTER,
    SALES_MANAGER,
    STATION_MANAGER,
)

DEFAULT_ROLE_PERMISSIONS = {
    DIRECTOR: dict(can_view=True, can_create=True, can_update=True,
                   can_approve=True, can_delete=True, can_report=True),
    ADMIN: dict(can_view=True, can_create=True, can_update=True,
                can_approve=True, can_delete=True, can_report=True),
    STATION_MANAGER: dict(can_view=True, can_create=True, can_update=True,
                          can_approve=True, can_delete=False, can_report=True),

    FINANCE_MANAGER: dict(can_view=True, can_create=True, can_update=True,
                          can_approve=True, can_delete=False, can_report=True),
    FINANCE: dict(can_view=True, can_create=True, can_update=True,
                  can_approve=True, can_delete=False, can_report=True),
    ACCOUNTANT: dict(can_view=True, can_create=False, can_update=True,
                     can_approve=False, can_delete=False, can_report=True),

    PROGRAMS_DIRECTOR: dict(can_view=True, can_create=True, can_update=True,
                            can_approve=True, can_delete=False, can_report=True),
    PRODUCER: dict(can_view=True, can_create=True, can_update=True,
                   can_approve=False, can_delete=False, can_report=False),
    PRODUCTION_MANAGER: dict(can_view=True, can_create=True, can_update=True,
                             can_approve=False, can_delete=False, can_report=True),
    PRESENTER: dict(can_view=True, can_create=False, can_update=False,
                    can_approve=False, can_delete=False, can_report=False),

    NEWS_EDITOR: dict(can_view=True, can_create=True, can_update=True,
                      can_approve=True, can_delete=False, can_report=True),
    REPORTER: dict(can_view=True, can_create=True, can_update=False,
                   can_approve=False, can_delete=False, can_report=False),

    SALES_MANAGER: dict(can_view=True, can_create=True, can_update=True,
                        can_approve=False, can_delete=False, can_report=True),
    MARKETING_OFFICER: dict(can_view=True, can_create=True, can_update=False,
                            can_approve=False, can_delete=False, can_report=False),

    BROADCAST_ENGINEER: dict(can_view=True, can_create=False, can_update=False,
                             can_approve=False, can_delete=False, can_report=False),

    HR_OFFICER: dict(can_view=True, can_create=True, can_update=True,
                     can_approve=False, can_delete=False, can_report=True),
    RECEPTION: dict(can_view=True, can_create=True, can_update=False,
                    can_approve=False, can_delete=False, can_report=False),
}

__all__ = ["DEFAULT_ROLE_PERMISSIONS"]