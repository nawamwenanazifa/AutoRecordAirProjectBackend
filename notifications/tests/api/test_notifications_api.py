from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from notifications.constants import NotificationCategory
from notifications.models import Notification


class NotificationsApiAuthenticationTests(APITestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(
            username="notification-user",
            email="notification-user@example.com",
            password="StrongPass!234",
        )
        self.other_user = user_model.objects.create_user(
            username="other-notification-user",
            email="other-notification-user@example.com",
            password="StrongPass!234",
        )
        self.user_notification = Notification.objects.create(
            recipient=self.user,
            category=NotificationCategory.SYSTEM,
            title="For this user",
        )
        Notification.objects.create(
            recipient=self.other_user,
            category=NotificationCategory.SYSTEM,
            title="For another user",
        )
        self.url = "/api/v1/notifications/"

    def test_authenticated_user_receives_only_own_notifications(self):
        token = RefreshToken.for_user(self.user).access_token
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        response = self.client.get(self.url, {"page_size": 10})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [row["id"] for row in response.data["results"]],
            [self.user_notification.pk],
        )

    def test_unauthenticated_request_is_rejected(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
