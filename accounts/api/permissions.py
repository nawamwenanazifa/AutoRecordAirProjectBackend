"""accounts/api/permissions.py — capabilities for staff accounts."""
from core.permissions import Capability

CanManageStaff = Capability("staff.manage")
CanViewPresenterDirectory = Capability("staff.view_presenters")
CanActivateUsers = Capability("staff.activate")

__all__ = ["CanActivateUsers", "CanManageStaff", "CanViewPresenterDirectory"]
