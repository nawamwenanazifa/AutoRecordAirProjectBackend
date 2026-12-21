import logging

import pytest
from rest_framework.test import APIClient

URL = "/api/v1/client-errors/"


@pytest.mark.django_db
def test_browser_crash_is_logged_as_an_error(caplog):
    client = APIClient()
    with caplog.at_level(logging.ERROR, logger="client_errors"):
        r = client.post(URL, {"message": "TypeError: x is undefined", "url": "/finance/invoices", "stack": "at InvoicePage"}, format="json")
    assert r.status_code == 204
    record = next(rec for rec in caplog.records if rec.name == "client_errors")
    assert record.levelno == logging.ERROR
    assert "TypeError: x is undefined" in record.getMessage()
    assert "/finance/invoices" in record.getMessage()


@pytest.mark.django_db
def test_a_bad_token_does_not_block_the_report():
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION="Bearer not-a-real-token")
    assert client.post(URL, {"message": "boom"}, format="json").status_code == 204


@pytest.mark.django_db
def test_reports_are_size_capped():
    client = APIClient()
    assert client.post(URL, {"message": ""}, format="json").status_code == 400
    assert client.post(URL, {"message": "x" * 1001}, format="json").status_code == 400
