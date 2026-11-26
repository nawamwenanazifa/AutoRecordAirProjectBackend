from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import Role
from clients.tests.factories import ClientFactory
from core.constants.choices import PaymentMethod
from finance.models import Invoice, Payment


class PaymentReceiptApiTests(APITestCase):
    def setUp(self):
        user_model = get_user_model()
        self.view_role, _ = Role.objects.get_or_create(
            name="finance", defaults={"can_view": True}
        )
        if not self.view_role.can_view:
            self.view_role.can_view = True
            self.view_role.save(update_fields=["can_view"])
        self.authorized_user = user_model.objects.create_user(
            username="receipt-finance",
            email="receipt-finance@example.com",
            password="StrongPass!234",
            role=self.view_role,
        )
        self.denied_role, _ = Role.objects.get_or_create(
            name="presenter", defaults={"can_view": False}
        )
        if self.denied_role.can_view:
            self.denied_role.can_view = False
            self.denied_role.save(update_fields=["can_view"])
        self.unauthorized_user = user_model.objects.create_user(
            username="receipt-presenter",
            email="receipt-presenter@example.com",
            password="StrongPass!234",
            role=self.denied_role,
        )
        client = ClientFactory()
        invoice = Invoice.objects.create(
            reference_number="INV-RECEIPT-TEST",
            client=client,
            amount=Decimal("500.00"),
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 31),
        )
        self.payment = Payment.objects.create(
            invoice=invoice,
            amount=Decimal("500.00"),
            method=PaymentMethod.CASH,
            received_at=timezone.now(),
            confirmed_at=timezone.now(),
            confirmed_by=self.authorized_user,
            receipt_number="RCP-RECEIPT-TEST",
        )
        self.url = f"/api/v1/finance/payments/{self.payment.pk}/download_receipt/"

    def test_finance_user_can_download_receipt_pdf(self):
        self.client.force_authenticate(user=self.authorized_user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF"))

    def test_user_without_finance_view_permission_is_denied(self):
        self.client.force_authenticate(user=self.unauthorized_user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_anonymous_user_is_denied(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
