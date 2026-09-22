"""core/constants/error_categories.py — stable category strings on
every application exception. Never rename an existing value once
shipped, only add new ones."""

SYSTEM = "system"
VALIDATION = "validation"
AUTHENTICATION = "authentication"
AUTHORIZATION = "authorization"
RESOURCE = "resource"
BUSINESS = "business"
AUDIT = "audit"

USER = "user"
DEPARTMENT = "department"
CLIENT = "client"
PROGRAM = "program"
FINANCE = "finance"
REQUISITION = "requisition"
HR = "hr"
REPORTING = "reporting"
NOTIFICATION = "notification"

__all__ = [
    "AUDIT", "AUTHENTICATION", "AUTHORIZATION", "BUSINESS", "CLIENT",
    "DEPARTMENT", "FINANCE", "HR", "NOTIFICATION", "PROGRAM", "REPORTING",
    "REQUISITION", "RESOURCE", "SYSTEM", "USER", "VALIDATION",
]