"""
applications/employee/exceptions.py
===================================

Application-level exceptions for the Employee application.

Every class inherits from one of the HTTP classes in core.exceptions,
so the global DRF handler renders them correctly.
"""
from core.exceptions import (
    BusinessRuleViolation,
    ConflictError,
    NotFound,
)


# =============================================================================
# NOT FOUND (404)
# =============================================================================

class EmployeeNotFound(NotFound):
    """The id doesn't resolve to a live staff member row."""
    message = "No employee found with the given ID."
    code = "EMPLOYEE_NOT_FOUND"


class RoleNotFound(NotFound):
    """The role slug doesn't match any seeded role."""
    message = "No role found with the given slug."
    code = "EMPLOYEE_ROLE_NOT_FOUND"


class DepartmentNotFound(NotFound):
    """The department id doesn't resolve to a live department row."""
    message = "No department found with the given ID."
    code = "EMPLOYEE_DEPARTMENT_NOT_FOUND"


# =============================================================================
# BUSINESS RULES (422)
# =============================================================================

class RoleNotAssignable(BusinessRuleViolation):
    """The acting user's role does not permit assigning the requested
    role to someone else.

    §4 — role hierarchy: a Station Manager cannot create a Director; a
    Finance Manager cannot create an HR Officer. The assignable-roles
    map in ``core.constants.roles`` is authoritative. This exception
    is raised when the actor's role set doesn't cover the target.
    """
    message = "Your role does not permit assigning this role."
    code = "EMPLOYEE_ROLE_NOT_ASSIGNABLE"


class CannotDeactivateSelf(BusinessRuleViolation):
    """An acting user cannot deactivate their own account.

    Prevents an accidental lockout: if you deactivate the only
    administrator, no one can reactivate you. This rule applies to
    everyone, including Directors."""
    message = "You cannot deactivate your own account."
    code = "EMPLOYEE_CANNOT_DEACTIVATE_SELF"


# =============================================================================
# CONFLICTS (409)
# =============================================================================

class EmployeeAlreadyInStatus(ConflictError):
    """The requested employment-status change is a no-op."""
    message = "This employee is already in that status."
    code = "EMPLOYEE_ALREADY_IN_STATUS"


class EmployeeUsernameTaken(ConflictError):
    """The requested username is already in use."""
    message = "A user with this username already exists."
    code = "EMPLOYEE_USERNAME_TAKEN"


__all__ = [
    "CannotDeactivateSelf",
    "DepartmentNotFound",
    "EmployeeAlreadyInStatus",
    "EmployeeNotFound",
    "EmployeeUsernameTaken",
    "RoleNotAssignable",
    "RoleNotFound",
]