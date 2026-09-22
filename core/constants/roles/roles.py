"""
core/constants/roles/roles.py

Canonical role slugs - spec section 3 (Departments Structure) plus
ACCOUNTANT, which the spec names only inside the Requisition module
(section 5/7) as functionally distinct from FINANCE - Finance reviews
and recommends spending, Accountant executes the actual payment once
Director-authorized. Keeping them separate preserves that segregation
of duties rather than letting one role both recommend and release
money.

Never rename a slug once it's shipped; add a migration-safe alias
instead.
"""

RECEPTION = "reception"
FINANCE = "finance"
ACCOUNTANT = "accountant"
PROGRAMS_DIRECTOR = "programs_director"
PRESENTER = "presenter"
STATION_MANAGER = "station_manager"
DIRECTOR = "director"
ADMIN = "admin"

ALL_ROLES = frozenset({
    RECEPTION, FINANCE, ACCOUNTANT, PROGRAMS_DIRECTOR, PRESENTER,
    STATION_MANAGER, DIRECTOR, ADMIN,
})

__all__ = [
    "ACCOUNTANT", "ADMIN", "ALL_ROLES", "DIRECTOR", "FINANCE",
    "PRESENTER", "PROGRAMS_DIRECTOR", "RECEPTION", "STATION_MANAGER",
]