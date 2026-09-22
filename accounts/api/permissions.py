"""accounts/api/permissions.py - module-specific permission wiring on
top of core's generic classes."""
from core.constants.roles.roles import ADMIN, DIRECTOR, STATION_MANAGER
from core.permissions import HasAnyRoleSlug


class CanManageStaff(HasAnyRoleSlug):
    required_roles = (STATION_MANAGER, DIRECTOR, ADMIN)