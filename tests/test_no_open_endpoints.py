"""No endpoint answers without a token, except signing in.

Walks every URL the project serves and calls it anonymously. Anything
other than 401 (or 404/405 for a path that needs a real id or method)
means data or an action is exposed.
"""
import re

import pytest
from django.test import override_settings
from django.urls import URLPattern, URLResolver, get_resolver
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db

PUBLIC = {
    "/api/v1/auth/login/", "/api/v1/auth/login/refresh/", "/api/v1/auth/logout/",
    "/api/v1/auth/password/reset/", "/api/v1/auth/password/reset/confirm/",
    "/api/v1/auth/login/2fa/",
    # A registered client asks for a texted code, then uses it to set a password.
    "/api/v1/auth/client-access/", "/api/v1/auth/client-access/confirm/",
    # Browser crash reports: write-only, size-capped and rate-limited.
    "/api/v1/client-errors/",
}
SAMPLE_ID = "00000000-0000-0000-0000-000000000001"


def _walk(patterns, prefix=""):
    for p in patterns:
        route = str(p.pattern)
        if isinstance(p, URLResolver):
            yield from _walk(p.url_patterns, prefix + route)
        elif isinstance(p, URLPattern):
            yield prefix + route


def _concrete(route):
    path = route.replace("^", "").replace("$", "").replace("\\.", ".")
    path = re.sub(r"\(\?P<[^>]+>[^)]*\)", SAMPLE_ID, path)
    path = re.sub(r"<int:[^>]+>", "1", path)
    path = re.sub(r"<[^>]+>", SAMPLE_ID, path)
    return "/" + path


def _api_paths():
    return sorted({_concrete(r) for r in _walk(get_resolver().url_patterns) if "(?P<format>" not in r})


def test_every_api_path_needs_a_token():
    c = APIClient()
    exposed = []
    paths = _api_paths()
    assert len(paths) > 50
    for path in paths:
        if path in PUBLIC or not path.startswith("/api/"):
            continue
        for method in ("get", "post"):
            status = getattr(c, method)(path, {}, format="json").status_code
            if status not in (401, 404, 405):
                exposed.append((method.upper(), path, status))
    assert exposed == []


def test_no_browsable_api_or_docs():
    c = APIClient()
    r = c.get("/api/v1/clients/", HTTP_ACCEPT="text/html")
    assert r["Content-Type"].startswith("application/json")
    for path in ("/api/v1/", "/api/schema/", "/api/docs/", "/swagger/", "/redoc/", "/"):
        assert c.get(path).status_code == 404, path


@override_settings(ADMIN_ENABLED=False)
def test_admin_site_is_not_served_in_production_by_default():
    from importlib import reload

    from django.urls import clear_url_caches

    import autorecords_air_project.urls as root

    reload(root)
    clear_url_caches()
    try:
        assert APIClient().get("/admin/login/").status_code == 404
    finally:
        with override_settings(ADMIN_ENABLED=True):
            reload(root)
        clear_url_caches()


def test_unknown_path_answers_json_not_html():
    r = APIClient().get("/nothing-here/")
    assert r.status_code == 404
    assert r["Content-Type"].startswith("application/json")


def test_sign_in_is_rate_limited():
    c = APIClient()
    codes = [
        c.post("/api/v1/auth/login/", {"username": "x", "password": "y"}, format="json").status_code
        for _ in range(22)
    ]
    assert codes[0] == 401 and codes[-1] == 429
