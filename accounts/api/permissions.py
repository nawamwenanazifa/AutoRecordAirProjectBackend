"""accounts/api/permissions.py - module-specific permission wiring on
top of core's generic classes."""
from core.constants.roles.roles import ADMIN, DIRECTOR, PROGRAMS_DIRECTOR, PRESENTER, STATION_MANAGER
from core.permissions import HasAnyRoleSlug


class CanManageStaff(HasAnyRoleSlug):
    required_roles = (STATION_MANAGER, DIRECTOR, ADMIN)


class CanViewPresenterDirectory(HasAnyRoleSlug):
    required_roles = (DIRECTOR, STATION_MANAGER, PRESENTER, PROGRAMS_DIRECTOR)
