"""core/api/exceptions.py — global DRF exception handler."""
from __future__ import annotations

import logging
from collections.abc import Mapping
from http import HTTPStatus
from typing import Any

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from django.utils import timezone
from rest_framework import status as drf_status
from rest_framework.exceptions import APIException, AuthenticationFailed as DRFAuthenticationFailed
from rest_framework.exceptions import NotAuthenticated as DRFNotAuthenticated
from rest_framework.exceptions import NotFound as DRFNotFound
from rest_framework.exceptions import PermissionDenied as DRFPermissionDenied
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_default_handler

from core.exceptions import BaseAppException

logger = logging.getLogger(__name__)


def custom_exception_handler(exc, context):
    timestamp = timezone.now().isoformat(timespec="seconds")
    request = context.get("request")
    view = context.get("view")
    cid = _correlation_id(request)

    if isinstance(exc, BaseAppException):
        _log(exc, request, view, level="warning" if exc.http_status < 500 else "error")
        return _response(exc.to_dict(), exc.http_status, cid)

    if isinstance(exc, DRFValidationError):
        _log(exc, request, view, level="warning")
        return _response(_envelope("VALIDATION_ERROR", _first_message(exc.detail),
                                   "validation", _normalise(exc.detail), cid, timestamp),
                         drf_status.HTTP_400_BAD_REQUEST, cid)

    if isinstance(exc, (DRFNotAuthenticated, DRFAuthenticationFailed)):
        _log(exc, request, view, level="warning")
        return _response(_envelope("AUTHENTICATION_ERROR",
                                   "Authentication credentials were not provided or are invalid.",
                                   "authentication", {}, cid, timestamp),
                         drf_status.HTTP_401_UNAUTHORIZED, cid)

    if isinstance(exc, DRFPermissionDenied):
        _log(exc, request, view, level="warning")
        return _response(_envelope("PERMISSION_DENIED",
                                   "You do not have permission to perform this action.",
                                   "authorization", {}, cid, timestamp),
                         drf_status.HTTP_403_FORBIDDEN, cid)

    if isinstance(exc, (DRFNotFound, Http404)):
        _log(exc, request, view, level="warning")
        return _response(_envelope("NOT_FOUND", "The requested resource was not found.",
                                   "resource", {}, cid, timestamp),
                         drf_status.HTTP_404_NOT_FOUND, cid)

    if isinstance(exc, DjangoPermissionDenied):
        _log(exc, request, view, level="warning")
        return _response(_envelope("PERMISSION_DENIED",
                                   "You do not have permission to perform this action.",
                                   "authorization", {}, cid, timestamp),
                         drf_status.HTTP_403_FORBIDDEN, cid)

    if isinstance(exc, DjangoValidationError):
        _log(exc, request, view, level="warning")
        message = exc.messages[0] if getattr(exc, "messages", None) else "Invalid input data."
        return _response(_envelope("VALIDATION_ERROR", message, "validation",
                                   _normalise(getattr(exc, "message_dict", None)), cid, timestamp),
                         drf_status.HTTP_400_BAD_REQUEST, cid)

    response = drf_default_handler(exc, context)
    if response is not None:
        _log(exc, request, view, level="warning")
        code = _default_code(response.status_code)
        return _response(_envelope(code, _response_message(response.data, exc),
                                   _default_category(response.status_code),
                                   _normalise(response.data), cid, timestamp),
                         response.status_code, cid)

    _log(exc, request, view, level="critical")
    return _response(_envelope("INTERNAL_SERVER_ERROR",
                               "An unexpected error occurred. Please try again later.",
                               "system", {}, cid, timestamp),
                     drf_status.HTTP_500_INTERNAL_SERVER_ERROR, cid)


def _envelope(code, message, category, extra, cid, timestamp):
    return {
        "error": {
            "code": code,
            "message": message,
            "category": category,
            "extra": dict(extra or {}),
            "correlation_id": cid,
            "timestamp": timestamp,
        }
    }


def _response(payload, status_code, correlation_id):
    response = Response(payload, status=status_code)
    if correlation_id:
        response["X-Correlation-ID"] = correlation_id
    return response


def _correlation_id(request):
    if request is None:
        return None
    headers = getattr(request, "headers", None)
    if headers and headers.get("X-Correlation-ID"):
        return str(headers.get("X-Correlation-ID"))
    meta = getattr(request, "META", None)
    if meta and meta.get("HTTP_X_CORRELATION_ID"):
        return str(meta.get("HTTP_X_CORRELATION_ID"))
    return None


def _normalise(detail):
    if detail is None:
        return {}
    if isinstance(detail, (list, tuple)):
        return {"non_field_errors": [str(i) for i in detail]}
    if isinstance(detail, dict):
        out = {}
        for k, v in detail.items():
            if isinstance(v, dict):
                out[str(k)] = _normalise(v)
            elif isinstance(v, (list, tuple)):
                out[str(k)] = [str(i) for i in v]
            else:
                out[str(k)] = [str(v)]
        return out
    return {"detail": [str(detail)]}


def _first_message(detail):
    if isinstance(detail, list) and detail:
        return str(detail[0])
    if isinstance(detail, dict):
        for errors in detail.values():
            if isinstance(errors, list) and errors:
                return str(errors[0])
    return "Invalid input data."


def _response_message(detail, exc):
    if isinstance(detail, dict) and detail.get("detail"):
        return str(detail["detail"])
    if isinstance(detail, list) and detail:
        return str(detail[0])
    if isinstance(exc, APIException) and getattr(exc, "detail", None):
        return str(exc.detail)
    return "API request failed."


def _default_code(status_code):
    mapping = {
        HTTPStatus.BAD_REQUEST: "BAD_REQUEST",
        HTTPStatus.UNAUTHORIZED: "AUTHENTICATION_ERROR",
        HTTPStatus.FORBIDDEN: "PERMISSION_DENIED",
        HTTPStatus.NOT_FOUND: "NOT_FOUND",
        HTTPStatus.METHOD_NOT_ALLOWED: "METHOD_NOT_ALLOWED",
        HTTPStatus.TOO_MANY_REQUESTS: "RATE_LIMIT_EXCEEDED",
    }
    return mapping.get(status_code, "CLIENT_ERROR" if 400 <= status_code < 500 else "API_ERROR")


def _default_category(status_code):
    if status_code == HTTPStatus.UNAUTHORIZED:
        return "authentication"
    if status_code == HTTPStatus.FORBIDDEN:
        return "authorization"
    if status_code == HTTPStatus.NOT_FOUND:
        return "resource"
    if status_code == HTTPStatus.BAD_REQUEST:
        return "validation"
    return "system"


def _log(exc, request, view, *, level="error"):
    view_name = view.__class__.__name__ if view else "UnknownView"
    method = getattr(request, "method", "UNKNOWN") if request else "UNKNOWN"
    path = getattr(request, "path", "UNKNOWN") if request else "UNKNOWN"
    log = getattr(logger, level, logger.error)
    log(
        "%s | %s %s | view=%s | correlation_id=%s | %s",
        exc.__class__.__name__, method, path, view_name,
        _correlation_id(request) or "-", exc,
        exc_info=level in {"error", "critical"},
    )