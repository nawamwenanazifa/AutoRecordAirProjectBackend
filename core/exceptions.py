"""core/exceptions.py — root application exception hierarchy."""
from __future__ import annotations

from typing import Any, ClassVar, Mapping, Optional

from django.utils import timezone
from http import HTTPStatus


class BaseAppException(Exception):
    message: ClassVar[str] = "An unexpected error occurred."
    code: ClassVar[str] = "UNEXPECTED_ERROR"
    status: ClassVar[int] = HTTPStatus.INTERNAL_SERVER_ERROR
    category: ClassVar[str] = "system"

    def __init__(self, message=None, code=None, extra=None, correlation_id=None):
        self.message = message or self.__class__.message
        self.code = code or self.__class__.code
        self.extra = dict(extra or {})
        self.correlation_id = correlation_id
        super().__init__(self.message)

    @property
    def http_status(self) -> int:
        return int(self.status)

    def to_dict(self):
        return {
            "error": {
                "code": self.code,
                "message": self.message,
                "category": self.category,
                "extra": self.extra,
                "correlation_id": self.correlation_id,
                "timestamp": timezone.now().isoformat(timespec="seconds"),
            }
        }

    def __str__(self):
        return f"[{self.code}] {self.message}"


# ---- HTTP-oriented ----

class ValidationError(BaseAppException):
    message = "Invalid input data."
    code = "VALIDATION_ERROR"
    status = HTTPStatus.BAD_REQUEST
    category = "validation"


class DuplicateError(BaseAppException):
    message = "A duplicate record already exists."
    code = "DUPLICATE_ERROR"
    status = HTTPStatus.BAD_REQUEST
    category = "validation"


class AuthenticationError(BaseAppException):
    message = "Authentication is required."
    code = "AUTHENTICATION_ERROR"
    status = HTTPStatus.UNAUTHORIZED
    category = "authentication"


class PermissionDenied(BaseAppException):
    message = "You do not have permission to perform this action."
    code = "PERMISSION_DENIED"
    status = HTTPStatus.FORBIDDEN
    category = "authorization"


class NotFound(BaseAppException):
    message = "The requested resource was not found."
    code = "NOT_FOUND"
    status = HTTPStatus.NOT_FOUND
    category = "resource"


class ConflictError(BaseAppException):
    message = "A conflict occurred with the current state of the resource."
    code = "CONFLICT_ERROR"
    status = HTTPStatus.CONFLICT
    category = "business"


class BusinessRuleViolation(BaseAppException):
    message = "The request violates a business rule."
    code = "BUSINESS_RULE_VIOLATION"
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    category = "business"


# ---- Domain bases ----

class ClientException(BaseAppException):
    message = "A client management error occurred."
    code = "CLIENT_ERROR"
    category = "client"


class UserException(BaseAppException):
    message = "A user error occurred."
    code = "USER_ERROR"
    category = "user"


class ProgramException(BaseAppException):
    message = "A program management error occurred."
    code = "PROGRAM_ERROR"
    category = "program"


class FinanceException(BaseAppException):
    message = "A finance error occurred."
    code = "FINANCE_ERROR"
    category = "finance"


class HRException(BaseAppException):
    message = "An HR error occurred."
    code = "HR_ERROR"
    category = "hr"


class RequisitionException(BaseAppException):
    message = "A requisition error occurred."
    code = "REQUISITION_ERROR"
    category = "requisition"


class ReportException(BaseAppException):
    message = "A reporting error occurred."
    code = "REPORT_ERROR"
    category = "report"


__all__ = [
    "AuthenticationError",
    "BaseAppException",
    "BusinessRuleViolation",
    "ClientException",
    "ConflictError",
    "DuplicateError",
    "FinanceException",
    "HRException",
    "NotFound",
    "PermissionDenied",
    "ProgramException",
    "ReportException",
    "RequisitionException",
    "UserException",
    "ValidationError",
]