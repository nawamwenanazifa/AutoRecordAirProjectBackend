from rest_framework import status
from rest_framework.test import APITestCase

from accounts.tests.factories import UserFactory


class AuthApiTests(APITestCase):
    def test_login_returns_access_and_refresh_tokens(self):
        user = UserFactory()
        user.set_password("StrongPass!234")
        user.save()

        response = self.client.post("/api/v1/auth/login/", {"username": user.username, "password": "StrongPass!234"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)