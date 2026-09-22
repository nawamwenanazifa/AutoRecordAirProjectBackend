"""
core/exceptions.py

Application exception hierarchy for AutoRecords Air. Defines a root
BaseAppException, common HTTP-oriented exceptions, and domain base
exceptions. core/api/exceptions.py (next step) converts these into a
consistent API error envelope.
"""
from __future__ import annotations

from collections.abc import Mapping
from http import HTTPStatus
from typing import Any, ClassVar

from django.utils import timezone


class BaseAppException(Exception):
    message: ClassVar[str] = "An unexpected error occurred."
    code: ClassVar[str] = "UNEXPECTED_ERROR"
    status: ClassVar[int | HTTPStatus] = HTTPStatus.INTERNAL_SERVER_ERROR
    category: ClassVar[str] = "system"

    def __init__(self, message=None, code=None, extra: Mapping[str, Any] | None = None, correlation_id: str | None = None):
        self.message = message or self.__class__.message
        self.code = code or self.__class__.code
        self.extra = dict(extra or {})
        self.correlation_id = correlation_id
        super().__init__(self.message)

    @property
    def http_status(self) -> int:
        return int(self.status)

    def to_dict(self) -> dict[str, dict[str, Any]]:
        return {"error": {
            "code": self.code, "message": self.message, "category": self.category,
            "extra": self.extra, "correlation_id": self.correlation_id,
            "timestamp": timezone.now().isoformat(timespec="seconds"),
        }}

    def __str__(self) -> str:
        return f"[{self.code}] {self.message}"


# ---- HTTP-oriented -----------------------------------------------------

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


# ---- Domain base exceptions --------------------------------------------
# Each app combines one of these with an HTTP-oriented exception above:
#
#   class ClientNotFound(ClientException, NotFound):
#       message = "No client found with the given ID."
#       code = "CLIENT_NOT_FOUND"

class ClientException(BaseAppException):
    message = "A client management error occurred."
    code = "CLIENT_ERROR"
    category = "client"


class UserException(BaseAppException):
    message = "A user error occurred."
    code = "USER_ERROR"
    category = "user"


__all__ = [
    "AuthenticationError", "BaseAppException", "BusinessRuleViolation",
    "ClientException", "ConflictError", "DuplicateError", "NotFound",
    "PermissionDenied", "UserException", "ValidationError",
]