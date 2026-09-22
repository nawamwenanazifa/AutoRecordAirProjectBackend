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