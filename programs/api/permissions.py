"""
programs/api/permissions.py
===========================
Module-specific DRF permission classes for Programs.

Role-based, following §2.B, §2.E and §4:

    Create / edit programs, categories, presenters   Programs Director, Station Manager, Director, Admin
    Approve or reject programs (scheduling approval) Programs Director, Station Manager, Director, Admin
    Schedule airtime                                  the above + Production Manager
    Clear a slot to air                               the above (not Production Manager)
    Log that a slot aired                             the above + Presenter, Producer (own slots only)
    Delete a program                                  Director, Station Manager, Admin

These were previously coarse permission codes compiled from each
role's create/approve flags, which let e.g. Finance approve programs.
"""
from core.constants.roles.role_groups import EXECUTIVE, PROGRAM_AUTHORITIES
from core.constants.roles.roles import (
    PRESENTER,
    PRODUCER,
    PRODUCTION_MANAGER,
)
from core.permissions import RoleRequired

CanCreateProgram = RoleRequired(PROGRAM_AUTHORITIES)
CanUpdateProgram = RoleRequired(PROGRAM_AUTHORITIES)
CanDeleteProgram = RoleRequired(EXECUTIVE)
CanApproveProgram = RoleRequired(PROGRAM_AUTHORITIES)
CanScheduleAirtime = RoleRequired(PROGRAM_AUTHORITIES, PRODUCTION_MANAGER)
CanClearAirtime = RoleRequired(PROGRAM_AUTHORITIES)
CanLogCompletion = RoleRequired(PROGRAM_AUTHORITIES, PRESENTER, PRODUCER)

__all__ = [
    "CanApproveProgram",
    "CanClearAirtime",
    "CanCreateProgram",
    "CanDeleteProgram",
    "CanLogCompletion",
    "CanScheduleAirtime",
    "CanUpdateProgram",
]
