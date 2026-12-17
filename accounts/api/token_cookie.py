"""accounts/api/token_cookie.py — the refresh token lives in a cookie.

The long-lived refresh token is never put in a response body. It is set
as an HttpOnly cookie that page scripts cannot read, so a script slipped
into a page cannot steal a session that lasts days. The cookie is sent
only to the sign-in endpoints (its path), only over HTTPS in production,
and only from the app's own site (SameSite).

The browser keeps the 30-minute access token in memory only.

Requests that use the cookie must carry ``X-Requested-With``: a plain
cross-site form cannot set that header, and a cross-site script would
need CORS approval for it.
"""
from django.conf import settings

COOKIE_PATH = "/api/v1/auth/"
CSRF_HEADER = "HTTP_X_REQUESTED_WITH"


def _name():
    return getattr(settings, "REFRESH_COOKIE_NAME", "ara_refresh")


def _max_age():
    return int(settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds())


def set_refresh_cookie(response, refresh):
    response.set_cookie(
        _name(),
        refresh,
        max_age=_max_age(),
        path=COOKIE_PATH,
        secure=getattr(settings, "REFRESH_COOKIE_SECURE", not settings.DEBUG),
        httponly=True,
        samesite=getattr(settings, "REFRESH_COOKIE_SAMESITE", "Strict"),
    )
    return response


def clear_refresh_cookie(response):
    response.delete_cookie(
        _name(), path=COOKIE_PATH, samesite=getattr(settings, "REFRESH_COOKIE_SAMESITE", "Strict"),
    )
    return response


def move_refresh_to_cookie(response):
    """Take ``refresh`` out of a successful response body into the cookie."""
    data = getattr(response, "data", None)
    if response.status_code < 400 and isinstance(data, dict) and data.get("refresh"):
        set_refresh_cookie(response, data.pop("refresh"))
    return response


def refresh_from_request(request):
    """The refresh token from the body (API clients) or the cookie
    (the browser app, which must also send X-Requested-With)."""
    token = request.data.get("refresh") if hasattr(request, "data") else None
    if token:
        return token
    if request.META.get(CSRF_HEADER):
        return request.COOKIES.get(_name())
    return None
