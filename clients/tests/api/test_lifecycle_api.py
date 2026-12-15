from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import Role
from clients.tests.factories import ClientFactory

User = get_user_model()


class ClientLifecycleApiTests(APITestCase):
    def setUp(self):
        role, _ = Role.objects.get_or_create(name="station_manager")
        self.user = User.objects.create_user(username="agent", email="agent@example.test", password="StrongPass!234", role=role)
        self.client.force_authenticate(user=self.user)

    def test_suspend_then_reactivate(self):
        client_obj = ClientFactory()

        response = self.client.post(f"/api/v1/clients/{client_obj.id}/suspend/", {"reason": "Overdue invoice"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], "suspended")

        response = self.client.post(f"/api/v1/clients/{client_obj.id}/reactivate/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], "active")

    def test_presenter_cannot_change_client_status(self):
        role, _ = Role.objects.get_or_create(name="presenter")
        presenter = User.objects.create_user(username="presenter", email="presenter@example.test", password="StrongPass!234", role=role)
        self.client.force_authenticate(user=presenter)
        client_obj = ClientFactory()

        response = self.client.post(f"/api/v1/clients/{client_obj.id}/blacklist/", {"reason": "x"})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
