"""core/constants/roles/display_names.py - human-readable labels."""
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

ROLE_DISPLAY_NAMES = {
    RECEPTION: "Reception / Front Desk / Cashier",
    FINANCE: "Finance",
    ACCOUNTANT: "Accountant",
    PROGRAMS_DIRECTOR: "Programs Director",
    PRESENTER: "Presenter",
    STATION_MANAGER: "Station Manager / Administrator",
    DIRECTOR: "Director",
    ADMIN: "System Administrator",
}

__all__ = ["ROLE_DISPLAY_NAMES"]