"""accounts/exceptions.py"""
from core.exceptions import UserException


class DuplicateEmployeeIdError(UserException):
    message = "A staff member with this employee ID already exists."
    code = "DUPLICATE_EMPLOYEE_ID"


class RoleNotAssignableError(UserException):
    message = "You are not permitted to assign this role."
    code = "ROLE_NOT_ASSIGNABLE"