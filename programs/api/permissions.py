"""
programs/api/permissions.py
===========================
Module-specific DRF permission classes for Programs.

Role-based, following §2.B, §2.E and §4:

    Create / edit programs, categories, presenters   Programs Director, Station Manager, Director, Admin
    Approve or reject programs (scheduling approval) Programs Director, Station Manager, Director, Admin
    Schedule airtime                                  the above + Production Manager
    Clear a slot to air                               the above (not Production Manager)
    Take a slot off air, move it, change its presenter    the above (not Production Manager)
    Log that a slot aired                             the above + Presenter, Producer (own slots only)
    Delete a program                                  Director, Station Manager, Admin

These were previously coarse permission codes compiled from each
role's create/approve flags, which let e.g. Finance approve programs.
"""
from core.permissions import Capability

CanCreateProgram = Capability("program.create")
CanUpdateProgram = Capability("program.update")
CanDeleteProgram = Capability("program.delete")
CanApproveProgram = Capability("program.approve")
CanScheduleAirtime = Capability("airtime.schedule")
CanClearAirtime = Capability("airtime.clear")
CanViewAllAirtime = Capability("airtime.view_all")
CanLogCompletion = Capability("airtime.log_completion")
CanViewShowLogs = Capability("showlog.view")
CanConfirmShow = Capability("showlog.confirm")

__all__ = [
    "CanApproveProgram",
    "CanClearAirtime",
    "CanConfirmShow",
    "CanViewShowLogs",
    "CanCreateProgram",
    "CanDeleteProgram",
    "CanLogCompletion",
    "CanScheduleAirtime",
    "CanUpdateProgram",
    "CanViewAllAirtime",
]
