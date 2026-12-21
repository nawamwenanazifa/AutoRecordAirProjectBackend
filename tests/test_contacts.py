"""Only real phone numbers and email addresses are accepted."""
from unittest import mock

import pytest
from django.core.exceptions import ValidationError
from rest_framework.test import APIClient

from core.validators import contacts
from core.validators.contacts import (
    is_mobile,
    normalize_phone,
    validate_email_address,
    validate_mobile_number,
    validate_phone_number,
)
from tests.helpers import make_user

pytestmark = pytest.mark.django_db

CLIENTS = "/api/v1/clients/"
USERS = "/api/v1/users/"


def _api(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


# --- phone numbers -----------------------------------------------------------

@pytest.mark.parametrize("raw,clean", [
    ("0772123456", "+256772123456"),
    ("0772 123 456", "+256772123456"),
    ("+256 772-123-456", "+256772123456"),
    ("256772123456", "+256772123456"),
    ("00256772123456", "+256772123456"),
    ("0702123456", "+256702123456"),
    ("+254712345678", "+254712345678"),   # Kenya
])
def test_real_numbers_are_normalised(raw, clean):
    validate_phone_number(raw)
    assert normalize_phone(raw) == clean


@pytest.mark.parametrize("raw", [
    "0772 12345",        # too short
    "07721234567",       # too long
    "0612345678",        # no such prefix in Uganda
    "0000000000",
    "12345",
    "abcdefghij",
    "+256",
])
def test_fake_numbers_are_refused(raw):
    with pytest.raises(ValidationError):
        validate_phone_number(raw)
    assert normalize_phone(raw) == ""


def test_landline_is_a_number_but_not_a_mobile():
    validate_phone_number("0414123456")
    assert not is_mobile("0414123456")
    with pytest.raises(ValidationError):
        validate_mobile_number("0414123456")
    validate_mobile_number("0772123456")


# --- email addresses -----------------------------------------------------------

@pytest.mark.parametrize("raw", [
    "plainaddress", "name@", "@domain.com", "name@domain", "na me@domain.com",
    "name@example.com", "name@site.test", "x@mailinator.com", "x@YOPMAIL.com",
])
def test_bad_emails_are_refused(raw):
    with pytest.raises(ValidationError):
        validate_email_address(raw)


def test_good_email_passes_without_dns(settings):
    settings.EMAIL_DOMAIN_CHECK = False
    validate_email_address("accounts@busogaone.com")


def test_domain_that_does_not_exist_is_refused(settings):
    settings.EMAIL_DOMAIN_CHECK = True
    with mock.patch.object(contacts, "_resolve", return_value=False):
        with pytest.raises(ValidationError) as exc:
            validate_email_address("someone@gmial-typo-domain.com")
    assert "does not exist" in exc.value.messages[0]


def test_domain_that_receives_mail_passes(settings):
    settings.EMAIL_DOMAIN_CHECK = True
    with mock.patch.object(contacts, "_resolve", return_value=True):
        validate_email_address("someone@realcompany.co.ug")


def test_dns_outage_does_not_block_saving(settings):
    settings.EMAIL_DOMAIN_CHECK = True
    with mock.patch.object(contacts, "_resolve", return_value=None):
        validate_email_address("someone@unreachable-dns.co.ug")


def test_resolver_reads_nxdomain_as_missing():
    import dns.resolver

    with mock.patch.object(dns.resolver.Resolver, "resolve", side_effect=dns.resolver.NXDOMAIN):
        assert contacts._resolve("nope.invalid-domain.ug") is False


def test_resolver_reads_timeouts_as_unknown():
    import dns.exception
    import dns.resolver

    with mock.patch.object(dns.resolver.Resolver, "resolve", side_effect=dns.exception.Timeout):
        assert contacts._resolve("slow.co.ug") is None


# --- through the API ------------------------------------------------------------

def _client_body(**over):
    body = {"client_type": "individual", "first_name": "Amina", "last_name": "Nakato",
            "phone_number": "0772 123456", "email": "Amina@BusogaOne.com"}
    body.update(over)
    return body


def test_client_registered_with_clean_contacts():
    r = _api(make_user("reception")).post(CLIENTS, _client_body(), format="json")
    assert r.status_code == 201, r.data
    assert r.data["phone_number"] == "+256772123456"
    assert r.data["email"] == "Amina@busogaone.com"


@pytest.mark.parametrize("field,value", [
    ("phone_number", "0772 12345"),
    ("phone_number", "0414123456"),          # landline cannot get SMS receipts
    ("email", "amina@mailinator.com"),
    ("email", "amina@nowhere"),
])
def test_client_with_fake_contact_is_refused(field, value):
    r = _api(make_user("reception")).post(CLIENTS, _client_body(**{field: value}), format="json")
    assert r.status_code == 400, r.data
    assert field in str(r.data)


def test_client_email_domain_checked_through_api(settings):
    settings.EMAIL_DOMAIN_CHECK = True
    with mock.patch.object(contacts, "_resolve", return_value=False):
        r = _api(make_user("reception")).post(
            CLIENTS, _client_body(email="amina@no-such-company-xyz.com"), format="json",
        )
    assert r.status_code == 400
    assert "email" in str(r.data)


def test_staff_email_and_phone_are_checked():
    director = make_user("director")
    staff = make_user("presenter")
    api = _api(director)
    r = api.patch(f"{USERS}{staff.pk}/", {"phone_number": "12345"}, format="json")
    assert r.status_code == 400 and "phone_number" in str(r.data)
    r = api.patch(f"{USERS}{staff.pk}/", {"email": "me@yopmail.com"}, format="json")
    assert r.status_code == 400 and "email" in str(r.data)
    r = api.patch(f"{USERS}{staff.pk}/", {"phone_number": "0752 123456", "email": "Presenter@BusogaOne.com"},
                  format="json")
    assert r.status_code == 200, r.data
    staff.refresh_from_db()
    assert staff.phone_number == "+256752123456"
    assert staff.email == "Presenter@busogaone.com"


def test_two_staff_cannot_share_an_email():
    director = make_user("director")
    a = make_user("presenter")
    b = make_user("presenter")
    a.email = "shared@busogaone.com"
    a.save(update_fields=["email"])
    r = _api(director).patch(f"{USERS}{b.pk}/", {"email": "SHARED@busogaone.com"}, format="json")
    assert r.status_code == 400
