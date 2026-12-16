"""core/views.py — plain JSON answers for anything outside the API.

Unknown paths and server errors get a short JSON body in the API's own
error shape, never an HTML page that could reveal the stack or the
list of routes.
"""
from django.http import JsonResponse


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
