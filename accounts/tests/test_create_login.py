"""python manage.py create_login: test and demo logins."""
import pytest
from django.contrib.auth import authenticate, get_user_model
from django.core.management import CommandError, call_command

from accounts.models import Role


@pytest.mark.django_db
def test_creates_a_producer_who_can_sign_in():
    Role.objects.get_or_create(name="producer")

    call_command("create_login", "producer_one", role="producer", password="Test@12345")

    user = get_user_model().objects.get(username="producer_one")
    assert user.role.name == "producer"
    assert user.can_sign_in
    assert authenticate(username="producer_one", password="Test@12345") == user


@pytest.mark.django_db
def test_running_again_resets_the_password():
    Role.objects.get_or_create(name="producer")
    call_command("create_login", "producer_one", role="producer", password="Test@12345")
    call_command("create_login", "producer_one", role="producer", password="Another@98765")
    assert get_user_model().objects.filter(username="producer_one").count() == 1
    assert authenticate(username="producer_one", password="Another@98765") is not None


@pytest.mark.django_db
def test_rejects_unknown_role_and_weak_password():
    Role.objects.get_or_create(name="producer")
    with pytest.raises(CommandError, match="Unknown role"):
        call_command("create_login", "x_one", role="wizard", password="Test@12345")
    with pytest.raises(CommandError, match="Password rejected"):
        call_command("create_login", "x_one", role="producer", password="short")
