"""
core/middleware.py

Request-scoped middleware: current-user thread-local (so model/service
code can attribute an action without the request being threaded
through every call) plus baseline request logging.
"""
import logging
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


class StaffActivityLogMiddleware:
    """
    Automatically logs POST, PUT, PATCH, and DELETE requests 
    into the StaffActivityLog table.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        # We only log mutations (not GET requests) and only if it was successful
        if request.method in ["POST", "PUT", "PATCH", "DELETE"] and response.status_code < 400:
            try:
                # Import inside the method to prevent Django AppRegistryNotReady errors
                from logs.models import StaffActivityLog
                
                user = getattr(request, "user", None)
                if user and user.is_authenticated:
                    ip = client_ip(request)

                    # Create a readable action string
                    method_map = {
                        "POST": "Created",
                        "PUT": "Updated (Full)",
                        "PATCH": "Updated (Partial)",
                        "DELETE": "Deleted"
                    }
                    action_verb = method_map.get(request.method, request.method)
                    path = request.path
                    
                    StaffActivityLog.objects.create(
                        user=user,
                        action=f"{action_verb} data",
                        details=f"Endpoint: {path}",
                        ip_address=ip
                    )
            except Exception as e:
                logger.error(f"Failed to log staff activity: {e}")

        return response