"""
conftest.py
===========

Project-level pytest configuration. Lives at the backend root so every
test module sees it.

Seeds roles once per test session. The test DB is created fresh on every
pytest run; migrations create the schema but not the seed data. Without
this, any fixture doing ``Role.objects.get(name=...)`` fails with
Role.DoesNotExist.

pytest-django's django_db_setup fixture is overridden here — the
standard pattern for "run something once before any test touches the
DB". Taking ``django_db_setup`` as a parameter resolves to the parent
(pytest-django's original) rather than recursing.
"""
import pytest
from django.core.management import call_command


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup, django_db_blocker):
    """Run migrations (via parent), then seed roles once for the session."""
    with django_db_blocker.unblock():
        call_command("seed_roles")

@pytest.fixture(autouse=True)
def _reset_throttles():
    """Rate-limit counters live in the cache; start every test clean."""
    from django.core.cache import cache

    cache.clear()
    yield


@pytest.fixture(autouse=True)
def _sms_in_memory(settings):
    """Client SMS go to an in-memory outbox in tests, sent inline."""
    from sms.backends import locmem

    settings.SMS_BACKEND = "sms.backends.locmem.LocMemSmsBackend"
    settings.SMS_SEND_IN_BACKGROUND = False
    settings.SMS_ENABLED = True
    locmem.outbox.clear()
    yield locmem.outbox
