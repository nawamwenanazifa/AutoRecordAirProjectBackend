"""core/views.py — plain JSON answers for anything outside the API.

Unknown paths and server errors get a short JSON body in the API's own
error shape, never an HTML page that could reveal the stack or the
list of routes.
"""
import logging

from django.db import connection
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

logger = logging.getLogger(__name__)


def _error(code, message, status):
    return JsonResponse({"error": {"code": code, "message": message}}, status=status)


def not_found(request, exception=None):
    return _error("NOT_FOUND", "Not found.", 404)


def server_error(request):
    return _error("SERVER_ERROR", "Something went wrong. Please try again.", 500)


def bad_request(request, exception=None):
    return _error("BAD_REQUEST", "Bad request.", 400)


def permission_denied(request, exception=None):
    return _error("PERMISSION_DENIED", "You do not have permission to do this.", 403)


@never_cache
@require_GET
def health(request):
    """Answer 200 when the app and its database respond, 503 otherwise.

    Says nothing about versions or configuration, so it is safe to leave
    open for an uptime monitor.
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:  # noqa: BLE001 - any failure means "not healthy"
        logger.exception("Health check: database unreachable")
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ok"})
