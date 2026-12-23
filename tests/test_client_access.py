"""A registered client creates or resets a password with a texted code, and
signs in with their phone number."""
import re
from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from clients.constants import ClientStatus
from clients.models import Client, ClientAccessCode
from clients.services.portal_login_service import create_portal_login, remove_portal_login
from outbox.models import OutboundMessage
from tests.helpers import make_user

pytestmark = pytest.mark.django_db
URL = "/api/v1/auth/client-access/"
PHONE, NAME = "0772123456", "Amina Nakato"
PASSWORD = "Bright-Harbour-42"


@pytest.fixture
def amina():
    return Client.objects.create(first_name="Amina", last_name="Nakato", phone_number="+256772123456")


def _post(url, **data):
    return APIClient().post(url, data, format="json")


def _ask(django_capture_on_commit_callbacks, name=NAME, phone=PHONE):
    with django_capture_on_commit_callbacks(execute=True):
        r = _post(URL, name=name, phone_number=phone)
    assert r.status_code == 200, r.data
    return r.data


def _confirm(code, password=PASSWORD, phone=PHONE):
    return _post(f"{URL}confirm/", phone_number=phone, code=code, password=password)


def _login(username, password=PASSWORD):
    return _post("/api/v1/auth/login/", username=username, password=password)


@pytest.fixture
def ask(django_capture_on_commit_callbacks, _outbox_in_memory):
    """Asks for a code and returns the one texted, or None."""
    def run(**kwargs):
        before = len(_outbox_in_memory)
        _ask(django_capture_on_commit_callbacks, **kwargs)
        sent = _outbox_in_memory[before:]
        return re.search(r"\b\d{6}\b", sent[0]["body"]).group() if sent else None
    return run


def _wait_a_minute():
    ClientAccessCode.objects.update(created_at=timezone.now() - timedelta(minutes=2))


def test_client_creates_a_password_and_comes_back(amina, ask):
    r = _confirm(ask(name="nakato  AMINA", phone="+256 772 123456"))
    assert r.status_code == 200, r.data
    user = User.objects.get(username=r.data["username"])
    assert user.client == amina and user.role.name == "client" and not user.is_active_staff

    for typed in (PHONE, "+256772123456", "0772 123 456", user.username):
        assert _login(typed).status_code == 200, typed
    api = APIClient()
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {_login(PHONE).data['access']}")
    assert api.get("/api/v1/portal/payments/").status_code == 200
    assert api.get("/api/v1/clients/").status_code == 403


def test_the_answer_never_says_who_is_a_client(amina, django_capture_on_commit_callbacks, _outbox_in_memory):
    known = _ask(django_capture_on_commit_callbacks)
    assert len(_outbox_in_memory) == 1
    assert _ask(django_capture_on_commit_callbacks, name="Somebody Else") == known
    assert _ask(django_capture_on_commit_callbacks, phone="0772999888") == known
    assert _ask(django_capture_on_commit_callbacks, phone="nonsense") == known
    assert len(_outbox_in_memory) == 1


def test_staff_cannot_read_or_resend_the_code(amina, ask):
    code = ask()
    msg = OutboundMessage.objects.get()
    assert code not in msg.body and msg.status == "sent"
    api = APIClient()
    api.force_authenticate(make_user("director"))
    assert api.post(f"/api/v1/outbox/messages/{msg.pk}/resend/").status_code == 400
    assert code not in ClientAccessCode.objects.get().code_hash


def test_a_code_that_failed_is_not_sent_late(amina, ask):
    from outbox.services import retry_pending

    ask()
    OutboundMessage.objects.update(status="failed", last_attempt_at=None)
    assert retry_pending() == []


def test_wrong_used_and_old_codes_are_refused(amina, ask):
    code = ask()
    wrong = "000000" if code != "000000" else "111111"
    assert _confirm(code, password="short").status_code == 400  # does not use up the code
    for _ in range(5):
        assert _confirm(wrong).status_code == 400
    assert _confirm(code).status_code == 400  # five wrong tries end it

    _wait_a_minute()
    code = ask()
    assert _confirm(code).status_code == 200
    assert _confirm(code).status_code == 400

    _wait_a_minute()
    code = ask()
    ClientAccessCode.objects.update(expires_at=timezone.now())
    assert _confirm(code).status_code == 400


def test_codes_are_limited_and_only_the_newest_works(amina, ask):
    first = ask()
    assert ask() is None  # within a minute
    codes = [first]
    for _ in range(4):
        _wait_a_minute()
        codes.append(ask())
    assert None not in codes
    _wait_a_minute()
    assert ask() is None  # five a day
    if codes[0] != codes[-1]:
        assert _confirm(codes[0]).status_code == 400
    assert _confirm(codes[-1]).status_code == 200


def test_resets_the_login_the_client_already_has(amina, ask):
    create_portal_login(client=amina, actor=None, username="amina", password="Old-Password-77")
    for _ in range(5):
        _login(PHONE, "wrong")
    assert _login(PHONE, "Old-Password-77").status_code == 401  # locked
    assert _confirm(ask()).data["username"] == "amina"
    assert _login(PHONE).status_code == 200
    assert _login("amina", "Old-Password-77").status_code == 401
    assert User.objects.filter(client=amina).count() == 1


def test_no_code_after_staff_closed_the_door(amina, ask):
    director = make_user("director")
    user = create_portal_login(client=amina, actor=director, username="amina", password=PASSWORD)
    remove_portal_login(client=amina, user=user, actor=director)
    assert ask() is None

    User.objects.filter(pk=user.pk).delete()
    code = ask()
    Client.objects.filter(pk=amina.pk).update(status=ClientStatus.BLACKLISTED)
    assert _confirm(code).status_code == 400
    _wait_a_minute()
    assert ask() is None


def test_a_new_number_ends_codes_sent_to_the_old_one(amina, ask):
    code = ask()
    Client.objects.filter(pk=amina.pk).update(phone_number="+256772123999")
    assert _confirm(code).status_code == 400


def test_a_phone_shared_by_two_clients(amina, ask):
    shop = Client.objects.create(client_type="company", company_name="Nile Traders", contact_person="Amina Nakato",
                                 phone_number=amina.phone_number)
    create_portal_login(client=amina, actor=None, username="amina", password=PASSWORD)
    r = _confirm(ask(name="Nile Traders"), password="Other-Harbour-43")
    assert User.objects.get(username=r.data["username"]).client == shop

    assert _login(PHONE, "Other-Harbour-43").status_code == 200
    User.objects.get(username="amina")
    same = User.objects.get(client=shop)
    same.set_password(PASSWORD)
    same.save()
    r = _login(PHONE)
    assert r.status_code == 401 and "username" in str(r.data)


def test_staff_do_not_sign_in_by_phone():
    user = make_user("reception")
    user.set_password(PASSWORD)
    user.phone_number = "+256772123456"
    user.save()
    assert _login(PHONE).status_code == 401
    assert _login(user.username).status_code == 200


def test_old_codes_are_cleared(amina, ask):
    ask()
    ClientAccessCode.objects.update(created_at=timezone.now() - timedelta(days=3))
    call_command("apply_retention")
    assert not ClientAccessCode.objects.exists()
