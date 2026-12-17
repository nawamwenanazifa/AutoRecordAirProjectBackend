from datetime import datetime, time
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from clients.tests.factories import ClientFactory
from finance.models import Invoice, Payment
from accounts.models import Role


def _staff(username, role_name):
    """A signed-in member of staff; the stats need the enrollment.view right."""
    role, _ = Role.objects.get_or_create(name=role_name)
    return get_user_model().objects.create_user(
        username=username, email=f"{username}@example.com", role=role, has_system_access=True,
    )


class CashierStatsSeriesTests(TestCase):
    def setUp(self):
        self.client_api = APIClient()
        self.client_api.force_authenticate(_staff("stats-user", "reception"))
        client = ClientFactory()
        today = timezone.localdate()
        self.invoice = Invoice.objects.create(
            reference_number="INV-STATS-TEST", client=client, amount=Decimal("1000"),
            period_start=today, period_end=today, status="issued",
        )

    def make_payment(self, method, amount, confirmed):
        today = timezone.localdate()
        received_at = timezone.make_aware(datetime.combine(today, time(10)))
        return Payment.objects.create(
            invoice=self.invoice, amount=Decimal(amount), method=method,
            received_at=received_at,
            confirmed_at=received_at if confirmed else None,
        )

    def test_extended_metrics_for_accounting_roles_and_cashier_compatibility(self):
        self.make_payment("cash", "100", True)
        self.make_payment("cash", "50", False)
        for role_name in ("accountant", "finance", "admin", "director", "station_manager"):
            user = _staff(f"stats-{role_name}", role_name)
            self.client_api.force_authenticate(user)
            response = self.client_api.get("/api/v1/programs/reports/cashier-stats/?days=7")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.data["payments_pending_confirmation"], 1)
            self.assertEqual(response.data["outstanding_balance"], 900)
            self.assertEqual(response.data["purchase_orders_waiting"], 0)
            self.assertEqual(response.data["requisitions_waiting"], 0)
        self.client_api.force_authenticate(_staff("stats-cashier", "reception"))
        cashier_response = self.client_api.get("/api/v1/programs/reports/cashier-stats/?days=7")
        self.assertEqual(cashier_response.status_code, 200)
        self.assertNotIn("payments_pending_confirmation", cashier_response.data)
    def test_confirmed_payments_only_and_method_totals(self):
        self.make_payment("cash", "100", True)
        self.make_payment("mobile_money", "250", True)
        self.make_payment("cash", "900", False)

        response = self.client_api.get("/api/v1/programs/reports/cashier-stats/?days=7")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["revenue_total"], 350)
        by_method = {item["method"]: item for item in response.data["payments_by_method"]}
        self.assertEqual(by_method["cash"]["total"], Decimal("100"))
        self.assertEqual(by_method["cash"]["count"], 1)
        self.assertEqual(by_method["mobile_money"]["count"], 1)
        self.assertEqual(response.data["payments_per_day"][-1]["value"], 2)

    def test_daily_series_are_zero_filled(self):
        response = self.client_api.get("/api/v1/programs/reports/cashier-stats/?days=7")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["revenue_per_day"]), 7)
        self.assertEqual([item["value"] for item in response.data["revenue_per_day"]], [0] * 7)
        self.assertEqual([item["value"] for item in response.data["payments_per_day"]], [0] * 7)

