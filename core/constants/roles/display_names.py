"""core/constants/roles/display_names.py — human-readable labels."""
from core.constants.roles.roles import (
    ACCOUNTANT,
    ADMIN,
    BROADCAST_ENGINEER,
    CLIENT,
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

ROLE_DISPLAY_NAMES = {
    DIRECTOR: "Director",
    STATION_MANAGER: "Station Manager",
    ADMIN: "System Administrator",
    FINANCE_MANAGER: "Finance Manager",
    FINANCE: "Finance Officer",
    ACCOUNTANT: "Accountant",
    PROGRAMS_DIRECTOR: "Programs Director",
    PRODUCER: "Program Producer",
    PRODUCTION_MANAGER: "Production Manager",
    PRESENTER: "Presenter",
    NEWS_EDITOR: "News Editor",
    REPORTER: "Reporter",
    SALES_MANAGER: "Sales Manager",
    MARKETING_OFFICER: "Marketing Officer",
    BROADCAST_ENGINEER: "Broadcast Engineer",
    HR_OFFICER: "HR Officer",
    CLIENT: "Client",
    RECEPTION: "Reception / Front Desk / Cashier",
}

__all__ = ["ROLE_DISPLAY_NAMES"]