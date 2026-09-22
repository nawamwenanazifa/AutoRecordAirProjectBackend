"""
core/api/exceptions.py

Global DRF exception handler for AutoRecords Air. Converts application,
DRF, and Django exceptions into one consistent API error envelope:

{"error": {"code": ..., "message": ..., "category": ..., "extra": {},
           "correlation_id": ..., "timestamp": ...}}
"""
from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.exceptions import AuthenticationFailed as DRFAuthenticationFailed
from rest_framework.exceptions import NotAuthenticated as DRFNotAuthenticated
from rest_framework.exceptions import NotFound as DRFNotFound
from rest_framework.exceptions import PermissionDenied as DRFPermissionDenied
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_default_handler

from core.exceptions import BaseAppException

logger = logging.getLogger(__name__)


def custom_exception_handler(exc: Exception, context: Mapping[str, Any]) -> Response:
    timestamp = timezone.now().isoformat(timespec="seconds")
    request = context.get("request")
    view = context.get("view")
    correlation_id = _correlation_id(request)

    if isinstance(exc, BaseAppException):
        exc.correlation_id = exc.correlation_id or correlation_id
        _log(exc, request, view, level="warning" if exc.http_status < 500 else "error")
        payload = exc.to_dict()
        payload["error"]["timestamp"] = timestamp
        return _response(payload, exc.http_status, correlation_id)

    if isinstance(exc, DRFValidationError):
        _log(exc, request, view, level="warning")
        return _response(_envelope("VALIDATION_ERROR", _first_message(exc.detail), "validation", _normalise(exc.detail), correlation_id, timestamp), status.HTTP_400_BAD_REQUEST, correlation_id)

    if isinstance(exc, (DRFNotAuthenticated, DRFAuthenticationFailed)):
        _log(exc, request, view, level="warning")
        return _response(_envelope("AUTHENTICATION_ERROR", "Authentication credentials were not provided or are invalid.", "authentication", {}, correlation_id, timestamp), status.HTTP_401_UNAUTHORIZED, correlation_id)

    if isinstance(exc, DRFPermissionDenied):
        _log(exc, request, view, level="warning")
        return _response(_envelope("PERMISSION_DENIED", "You do not have permission to perform this action.", "authorization", {}, correlation_id, timestamp), status.HTTP_403_FORBIDDEN, correlation_id)

    if isinstance(exc, DRFNotFound):
        _log(exc, request, view, level="warning")
        return _response(_envelope("NOT_FOUND", "The requested resource was not found.", "resource", {}, correlation_id, timestamp), status.HTTP_404_NOT_FOUND, correlation_id)

    if isinstance(exc, Http404):
        _log(exc, request, view, level="warning")
        return _response(_envelope("NOT_FOUND", "The requested resource was not found.", "resource", {}, correlation_id, timestamp), status.HTTP_404_NOT_FOUND, correlation_id)

    if isinstance(exc, DjangoPermissionDenied):
        _log(exc, request, view, level="warning")
        return _response(_envelope("PERMISSION_DENIED", "You do not have permission to perform this action.", "authorization", {}, correlation_id, timestamp), status.HTTP_403_FORBIDDEN, correlation_id)

    if isinstance(exc, DjangoValidationError):
        _log(exc, request, view, level="warning")
        message = str(exc.messages[0]) if getattr(exc, "messages", None) else "Invalid input data."
        return _response(_envelope("VALIDATION_ERROR", message, "validation", _normalise(getattr(exc, "message_dict", None)), correlation_id, timestamp), status.HTTP_400_BAD_REQUEST, correlation_id)

    response = drf_default_handler(exc, context)
    if response is not None:
        _log(exc, request, view, level="warning")
        code = response.status_code
        return _response(_envelope(_default_code(code), _response_message(response.data, exc), _default_category(code), _normalise(response.data), correlation_id, timestamp), code, correlation_id)

    _log(exc, request, view, level="critical")
    return _response(_envelope("INTERNAL_SERVER_ERROR", "An unexpected error occurred. Please try again later.", "system", {}, correlation_id, timestamp), status.HTTP_500_INTERNAL_SERVER_ERROR, correlation_id)


def _envelope(code, message, category, extra, correlation_id, timestamp):
    return {"error": {"code": code, "message": message, "category": category, "extra": dict(extra or {}), "correlation_id": correlation_id, "timestamp": timestamp}}


def _response(payload, status_code, correlation_id):
    response = Response(payload, status=status_code)
    if correlation_id:
        response["X-Correlation-ID"] = correlation_id
    return response


def _correlation_id(request) -> str | None:
    if request is None:
        return None
    headers = getattr(request, "headers", None)
    if headers and headers.get("X-Correlation-ID"):
        return str(headers.get("X-Correlation-ID"))
    meta = getattr(request, "META", None)
    if meta and meta.get("HTTP_X_CORRELATION_ID"):
        return str(meta.get("HTTP_X_CORRELATION_ID"))
    return None


def _normalise(detail: Any) -> dict[str, Any]:
    if detail is None:
        return {}
    if isinstance(detail, (list, tuple)):
        return {"non_field_errors": [str(i) for i in detail]}
    if isinstance(detail, dict):
        return {str(k): (_normalise(v) if isinstance(v, dict) else [str(i) for i in v] if isinstance(v, (list, tuple)) else [str(v)]) for k, v in detail.items()}
    return {"detail": [str(detail)]}


def _first_message(detail: Any) -> str:
    if isinstance(detail, list) and detail:
        return str(detail[0])
    if isinstance(detail, dict):
        for errors in detail.values():
            if isinstance(errors, list) and errors:
                return str(errors[0])
    return "Invalid input data."


def _response_message(data: Any, exc: Exception) -> str:
    if isinstance(data, dict) and data.get("detail"):
        return str(data["detail"])
    if isinstance(data, list) and data:
        return str(data[0])
    if isinstance(exc, APIException) and getattr(exc, "detail", None):
        return str(exc.detail)
    return "API request failed."


def _default_code(status_code: int) -> str:
    mapping = {
        status.HTTP_400_BAD_REQUEST: "BAD_REQUEST",
        status.HTTP_401_UNAUTHORIZED: "AUTHENTICATION_ERROR",
        status.HTTP_403_FORBIDDEN: "PERMISSION_DENIED",
        status.HTTP_404_NOT_FOUND: "NOT_FOUND",
        status.HTTP_405_METHOD_NOT_ALLOWED: "METHOD_NOT_ALLOWED",
        status.HTTP_429_TOO_MANY_REQUESTS: "RATE_LIMIT_EXCEEDED",
    }
    if status_code in mapping:
        return mapping[status_code]
    return "CLIENT_ERROR" if 400 <= status_code < 500 else "API_ERROR"


def _default_category(status_code: int) -> str:
    if status_code == status.HTTP_401_UNAUTHORIZED:
        return "authentication"
    if status_code == status.HTTP_403_FORBIDDEN:
        return "authorization"
    if status_code == status.HTTP_404_NOT_FOUND:
        return "resource"
    if status_code == status.HTTP_400_BAD_REQUEST:
        return "validation"
    return "system"


def _log(exc: Exception, request: Any, view: Any, *, level: str = "error") -> None:
    view_name = view.__class__.__name__ if view else "UnknownView"
    method = getattr(request, "method", "UNKNOWN") if request else "UNKNOWN"
    path = getattr(request, "path", "UNKNOWN") if request else "UNKNOWN"
    log = getattr(logger, level, logger.error)
    log("%s | %s %s | view=%s | correlation_id=%s | %s", exc.__class__.__name__, method, path, view_name, _correlation_id(request) or "-", exc, exc_info=level in {"error", "critical"})