"""accounts/api/permissions.py — capabilities for staff accounts."""
from core.permissions import Capability

CanManageStaff = Capability("staff.manage")
CanViewPresenterDirectory = Capability("staff.view_presenters")

__all__ = ["CanManageStaff", "CanViewPresenterDirectory"]
