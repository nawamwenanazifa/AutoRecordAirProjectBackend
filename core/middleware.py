"""
core/middleware.py

Request-scoped middleware: current-user thread-local (so model/service
code can attribute an action without the request being threaded
through every call) plus baseline request logging.
"""
import logging
import re
import threading
import time

logger = logging.getLogger("core.middleware")
_thread_locals = threading.local()


def get_current_user():
    return getattr(_thread_locals, "user", None)


class CurrentUserMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        _thread_locals.user = getattr(request, "user", None)
        try:
            return self.get_response(request)
        finally:
            _thread_locals.user = None


class RequestLoggingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start = time.monotonic()
        response = self.get_response(request)
        duration_ms = (time.monotonic() - start) * 1000
        logger.info("%s %s -> %s (%.1fms)", request.method, request.get_full_path(), response.status_code, duration_ms)
        return response


# --- NEW: Staff Activity Audit Trail ---
def client_ip(request):
    """The caller's address. X-Forwarded-For is only trusted as far as
    our own proxies (NUM_PROXIES) wrote it; the left-most entries can be
    typed by anyone."""
    from django.conf import settings

    proxies = settings.REST_FRAMEWORK.get("NUM_PROXIES") or 0
    forwarded = [a.strip() for a in request.META.get("HTTP_X_FORWARDED_FOR", "").split(",") if a.strip()]
    if proxies and forwarded:
        return forwarded[-min(proxies, len(forwarded))]
    return request.META.get("REMOTE_ADDR")


# Path parts that identify a record, not what was done.
_RECORD_ID = re.compile(r"^(\d+|[0-9a-f]{8}-[0-9a-f-]{27})$", re.IGNORECASE)
# Addresses that end in what was done: /finance/expenses/record/.
_ACTIONS = {
    "assign", "book", "calculate", "clock in", "clock out", "issue", "pay",
    "read all", "record", "request", "schedule", "toggle",
}
_VERBS = {"POST": "Created", "PUT": "Updated", "PATCH": "Updated", "DELETE": "Deleted"}


def describe_request(method, path):
    """What a request did, in words: ``POST /api/v1/finance/payments/<id>/confirm/``
    is "Confirm: payments"."""
    parts = [p for p in path.removeprefix("/api/v1").split("/") if p]
    words = [p.replace("-", " ").replace("_", " ") for p in parts if not _RECORD_ID.match(p)]
    if not words:
        return _VERBS[method]
    if method == "POST" and len(words) > 1:
        if words[-1] == "create":
            return f"Created: {words[-2]}"
        # .../<id>/confirm/
        acts_on_record = _RECORD_ID.match(parts[-2]) and not _RECORD_ID.match(parts[-1])
        if words[-1] in _ACTIONS or acts_on_record:
            return f"{words[-1].capitalize()}: {words[-2]}"
    return f"{_VERBS[method]}: {words[-1]}"


def log_staff_activity(request, user, action, details=""):
    """Add a line to the staff activity log. Never fails the request."""
    try:
        # Imported here: the app registry is not ready when this module loads.
        from logs.models import StaffActivityLog

        StaffActivityLog.objects.create(
            user=user, action=action[:255], details=details, ip_address=client_ip(request),
        )
    except Exception:  # noqa: BLE001
        logger.exception("Failed to log staff activity")


class StaffActivityLogMiddleware:
    """Records every successful change (POST, PUT, PATCH, DELETE) a
    signed-in user makes. Signing in and out are recorded by those views,
    where the user is known."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.method in _VERBS and response.status_code < 400:
            user = getattr(request, "user", None)
            if user and user.is_authenticated:
                log_staff_activity(request, user, describe_request(request.method, request.path), request.path)
        return response
