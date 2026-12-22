"""GET /users/producers/: the producer box on the new-program form."""
import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from accounts.models import Role


def _user(username, role_slug, **extra):
    role, _ = Role.objects.get_or_create(name=role_slug)
    return get_user_model().objects.create_user(
        username=username, email=f"{username}@example.com", password="StrongPass!234",
        role=role, has_system_access=True, **extra,
    )


@pytest.mark.django_db
def test_programs_director_sees_producers_only():
    director = _user("pd", "programs_director")
    _user("prod", "producer")
    _user("pm", "production_manager")
    _user("pres", "presenter")
    _user("gone", "producer", is_active=False)
    client = APIClient()
    client.force_authenticate(user=director)

    response = client.get("/api/v1/users/producers/")

    assert response.status_code == 200
    assert sorted(row["username"] for row in response.json()) == ["pm", "prod"]


@pytest.mark.django_db
def test_cashier_cannot_list_producers():
    client = APIClient()
    client.force_authenticate(user=_user("desk", "reception"))
    assert client.get("/api/v1/users/producers/").status_code == 403
