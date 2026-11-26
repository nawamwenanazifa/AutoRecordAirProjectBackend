"""
programs/api/permissions.py
===========================

Module-specific DRF permission classes for Programs.

Uses the Permission() factory from core.permissions.base. Each class
gates on one granular permission code from ProgramPermission.
"""
from core.constants.permissions.programs_permissions import ProgramPermission
from core.permissions.base import Permission

CanViewProgram = Permission(ProgramPermission.VIEW_PROGRAM)
CanCreateProgram = Permission(ProgramPermission.CREATE_PROGRAM)
CanUpdateProgram = Permission(ProgramPermission.UPDATE_PROGRAM)
CanDeleteProgram = Permission(ProgramPermission.DELETE_PROGRAM)
CanApproveProgram = Permission(ProgramPermission.APPROVE_PROGRAM_SCHEDULING)
CanClearAirtime = Permission(ProgramPermission.CLEAR_AIRTIME)
CanLogCompletion = Permission(ProgramPermission.LOG_AIRTIME_COMPLETION)

__all__ = [
    "CanApproveProgram",
    "CanClearAirtime",
    "CanCreateProgram",
    "CanDeleteProgram",
    "CanLogCompletion",
    "CanUpdateProgram",
    "CanViewProgram",
]