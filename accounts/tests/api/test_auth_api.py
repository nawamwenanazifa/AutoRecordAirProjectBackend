from rest_framework import status
from rest_framework.test import APITestCase

from accounts.tests.factories import UserFactory


class AuthApiTests(APITestCase):
    def test_login_returns_access_token_and_refresh_cookie(self):
        user = UserFactory()
        user.set_password("StrongPass!234")
        user.save()

        response = self.client.post("/api/v1/auth/login/", {"username": user.username, "password": "StrongPass!234"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        # The refresh token is only in an HttpOnly cookie, never the body.
        self.assertNotIn("refresh", response.data)
        cookie = response.cookies["ara_refresh"]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["path"], "/api/v1/auth/")
        self.assertEqual(cookie["samesite"], "Strict")