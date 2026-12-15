"""accounts/models/__init__.py"""
from accounts.models.department_model import Branch, Company, Department  # noqa: F401
from accounts.models.role_model import Role  # noqa: F401
from accounts.models.user_model import User  # noqa: F401
from accounts.models.permission_model import UserPermission

__all__ = [
    "Branch",
    "Company",
    "Department",
    "Role",
    "User",
]