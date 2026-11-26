from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import Department
from messaging.models import InternalMessage


class MessagingInboxApiTests(APITestCase):
    def setUp(self):
        user_model = get_user_model()
        self.department = Department.objects.create(
            name="Messaging test department", code="MSG"
        )
        self.sender = user_model.objects.create_user(
            username="message-sender",
            email="message-sender@example.com",
            password="StrongPass!234",
            department=self.department,
        )
        self.recipient = user_model.objects.create_user(
            username="message-recipient",
            email="message-recipient@example.com",
            password="StrongPass!234",
            department=self.department,
        )
        self.other_user = user_model.objects.create_user(
            username="message-other",
            email="message-other@example.com",
            password="StrongPass!234",
        )
        self.departmentless_observer = user_model.objects.create_user(
            username="departmentless-observer",
            email="departmentless-observer@example.com",
            password="StrongPass!234",
        )
        self.inbox_message = InternalMessage.objects.create(
            sender=self.sender,
            recipient=self.recipient,
            subject="Inbox message",
            body="Visible to the recipient.",
        )
        self.department_message = InternalMessage.objects.create(
            sender=self.sender,
            department=self.department,
            subject="Department message",
            body="Visible to department members.",
        )
        self.other_message = InternalMessage.objects.create(
            sender=self.sender,
            recipient=self.other_user,
            subject="Other user's message",
            body="Must not appear in this inbox.",
        )
        self.deleted_private_message = InternalMessage.objects.create(
            sender=self.sender,
            recipient=self.other_user,
            subject="Deleted private message",
            body="Must not appear in another user's trash.",
            recipient_deleted=True,
        )
        self.url = "/api/v1/messaging/"

    def test_inbox_folder_returns_only_messages_for_current_user(self):
        token = RefreshToken.for_user(self.recipient).access_token
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        response = self.client.get(self.url, {"folder": "inbox"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        returned_ids = {row["id"] for row in response.data["results"]}
        self.assertEqual(
            returned_ids,
            {str(self.inbox_message.pk), str(self.department_message.pk)},
        )
        self.assertNotIn(str(self.other_message.pk), returned_ids)

    def test_sent_folder_uses_existing_folder_filter(self):
        token = RefreshToken.for_user(self.sender).access_token
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        response = self.client.get(self.url, {"folder": "sent"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        returned_ids = {row["id"] for row in response.data["results"]}
        self.assertEqual(
            returned_ids,
            {
                str(self.inbox_message.pk),
                str(self.department_message.pk),
                str(self.other_message.pk),
                str(self.deleted_private_message.pk),
            },
        )

    def test_unauthenticated_user_cannot_read_messages(self):
        response = self.client.get(self.url, {"folder": "inbox"})

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_user_without_department_cannot_see_other_users_private_messages(self):
        token = RefreshToken.for_user(self.departmentless_observer).access_token
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        inbox = self.client.get(self.url, {"folder": "inbox"})
        trash = self.client.get(self.url, {"folder": "trash"})

        self.assertEqual(inbox.status_code, status.HTTP_200_OK)
        self.assertEqual(trash.status_code, status.HTTP_200_OK)
        self.assertEqual(inbox.data["results"], [])
        self.assertEqual(trash.data["results"], [])
