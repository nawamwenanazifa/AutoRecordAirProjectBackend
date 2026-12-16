"""accounts/api/permissions.py — capabilities for staff accounts."""
from core.permissions import Capability

CanManageStaff = Capability("staff.manage")
CanViewPresenterDirectory = Capability("staff.view_presenters")
CanActivateUsers = Capability("staff.activate")
CanGrantAccess = Capability("staff.grant_access")

__all__ = ["CanActivateUsers", "CanGrantAccess", "CanManageStaff", "CanViewPresenterDirectory"]
