"""The health check answers without a token and reveals nothing else."""
from unittest import mock

import pytest
from django.db.utils import OperationalError
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


def test_health_ok_without_token():
    r = APIClient().get("/healthz/")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}
    assert "no-cache" in r["Cache-Control"]


def test_health_reports_database_failure():
    with mock.patch("core.views.connection.cursor", side_effect=OperationalError("down")):
        r = APIClient().get("/healthz/")
    assert r.status_code == 503
    assert r.json() == {"status": "unavailable"}


def test_health_is_get_only():
    assert APIClient().post("/healthz/").status_code == 405
