"""python manage.py create_client_login: a client and their login in one step."""
import pytest
from django.core.management import CommandError, call_command
from rest_framework.test import APIClient

from accounts.models import User
from clients.models import Client
from clients.tests.factories import ClientFactory

pytestmark = pytest.mark.django_db
PASSWORD = "Test@12345"
NEW = {"password": PASSWORD, "name": "Amina Nakato", "phone": "0772123456"}


def _portal_status(username, password=PASSWORD):
    api = APIClient()
    r = api.post("/api/v1/auth/login/", {"username": username, "password": password}, format="json")
    if r.status_code != 200:
        return r.status_code
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {r.data['access']}")
    return api.get("/api/v1/portal/payments/").status_code


def test_creates_a_client_who_can_sign_in():
    call_command("create_client_login", "amina", **NEW)
    user = User.objects.get(username="amina")
    assert (user.client.display_name, user.client.phone_number) == ("Amina Nakato", "+256772123456")
    assert not user.is_active_staff
    assert _portal_status("amina") == 200


def test_company_and_existing_client():
    call_command("create_client_login", "nile", **NEW, company="Nile Traders")
    assert User.objects.get(username="nile").client.display_name == "Nile Traders"

    client = ClientFactory()
    call_command("create_client_login", "known", password=PASSWORD, client=client.client_code)
    assert User.objects.get(username="known").client == client


def test_running_it_again_only_sets_the_password():
    call_command("create_client_login", "amina", **NEW)
    call_command("create_client_login", "amina", **{**NEW, "password": "Another@98765"})
    assert Client.objects.count() == 1
    assert _portal_status("amina") == 401
    assert _portal_status("amina", "Another@98765") == 200

    with pytest.raises(CommandError, match="already belongs"):
        call_command("create_client_login", "amina", password=PASSWORD, client=ClientFactory().client_code)


@pytest.mark.parametrize("options, message", [
    ({"password": PASSWORD}, "give --name"),
    ({**NEW, "phone": "123"}, "phone"),
    ({**NEW, "password": "short"}, "too short"),
    ({"password": PASSWORD, "client": "CLI-NONE"}, "no client"),
    ({**NEW, "client": "CLI-NONE"}, "not both"),
])
def test_refusals_leave_nothing_behind(options, message):
    with pytest.raises(CommandError, match=f"(?i){message}"):
        call_command("create_client_login", "amina", **options)
    assert not Client.objects.exists() and not User.objects.filter(username="amina").exists()


def test_a_staff_login_is_never_taken_over():
    User.objects.create_user("amina", password=PASSWORD)
    with pytest.raises(CommandError, match="taken"):
        call_command("create_client_login", "amina", **NEW)
    assert not Client.objects.exists()


def test_create_login_sends_clients_here():
    with pytest.raises(CommandError, match="create_client_login"):
        call_command("create_login", "amina", role="client", password=PASSWORD)
