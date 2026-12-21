from datetime import datetime, time
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Role
from clients.tests.factories import ClientFactory
from finance.models import CashHandover, Invoice, Payment
from hr.models import Attendance


def _staff(username, role_name):
    role, _ = Role.objects.get_or_create(name=role_name)
    return get_user_model().objects.create_user(
        username=username, email=f"{username}@example.com", role=role, has_system_access=True,
    )


class CashHandoverApiTests(TestCase):
    def setUp(self):
        self.api = APIClient()
        self.cashier = _staff("hnd-cashier", "reception")
        self.other_cashier = _staff("hnd-cashier2", "reception")
        self.accountant = _staff("hnd-accountant", "accountant")
        self.today = timezone.localdate()
        self.invoice = Invoice.objects.create(
            reference_number="INV-HND-TEST", client=ClientFactory(), amount=Decimal("1000000"),
            period_start=self.today, period_end=self.today, status="issued",
        )
        at = timezone.make_aware(datetime.combine(self.today, time(10)))
        for amount, method, user in [
            ("100000", "cash", self.cashier),
            ("50000", "cash", self.cashier),
            ("200000", "mobile_money", self.cashier),
            ("70000", "cash", self.other_cashier),
        ]:
            Payment.objects.create(invoice=self.invoice, amount=Decimal(amount), method=method,
                                   received_at=at, recorded_by=user)
        Attendance.objects.create(user=self.cashier, date=self.today, status="present",
                                  check_in=time(8, 0), check_out=time(16, 30))

    def test_cashier_sees_day_collections(self):
        self.api.force_authenticate(self.cashier)
        r = self.api.get(f"/api/v1/finance/collections/?date={self.today.isoformat()}")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Decimal(r.data["total_receipts"]), Decimal("420000"))
        self.assertEqual(Decimal(r.data["cash_collected"]), Decimal("220000"))
        self.assertEqual(r.data["receipts_count"], 4)
        self.assertEqual(Decimal(r.data["mine"]["cash_collected"]), Decimal("150000"))
        self.assertEqual(r.data["mine"]["shift"]["shift_minutes"], 510)
        self.assertEqual(len(r.data["payments"]), 4)

    def test_presenter_cannot_see_collections(self):
        self.api.force_authenticate(_staff("hnd-presenter", "presenter"))
        r = self.api.get("/api/v1/finance/collections/")
        self.assertEqual(r.status_code, 403)

    def test_handover_records_shift_cash_and_variance(self):
        self.api.force_authenticate(self.cashier)
        r = self.api.post("/api/v1/finance/cash-handovers/", {"amount_handed_over": "145000"}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["handed_by"], self.cashier.pk)
        self.assertEqual(Decimal(r.data["cash_collected"]), Decimal("150000"))
        self.assertEqual(Decimal(r.data["variance"]), Decimal("-5000"))
        self.assertEqual(r.data["shift_minutes"], 510)
        self.assertTrue(r.data["reference_number"].startswith("HND"))

        again = self.api.post("/api/v1/finance/cash-handovers/", {"amount_handed_over": "1"}, format="json")
        self.assertEqual(again.status_code, 422)

    def test_cashier_cannot_hand_over_for_someone_else(self):
        self.api.force_authenticate(self.cashier)
        r = self.api.post("/api/v1/finance/cash-handovers/",
                          {"amount_handed_over": "1", "handed_by": self.other_cashier.pk}, format="json")
        self.assertEqual(r.status_code, 403)

    def test_cashier_sees_only_own_handovers_and_accountant_receives(self):
        self.api.force_authenticate(self.other_cashier)
        self.api.post("/api/v1/finance/cash-handovers/", {"amount_handed_over": "70000"}, format="json")
        self.api.force_authenticate(self.cashier)
        mine = self.api.post("/api/v1/finance/cash-handovers/", {"amount_handed_over": "150000"}, format="json")
        listed = self.api.get("/api/v1/finance/cash-handovers/")
        self.assertEqual(listed.data["count"] if "count" in listed.data else len(listed.data), 1)

        own = self.api.post(f"/api/v1/finance/cash-handovers/{mine.data['id']}/receive/", {}, format="json")
        self.assertEqual(own.status_code, 403)  # cashier lacks finance.confirm_payment

        self.api.force_authenticate(self.accountant)
        r = self.api.post(f"/api/v1/finance/cash-handovers/{mine.data['id']}/receive/", {}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["status"], "received")
        self.assertEqual(CashHandover.objects.filter(status="received").count(), 1)


class InvoiceIssuerCannotConfirmTests(TestCase):
    def test_issuer_cannot_confirm_payment_on_own_invoice(self):
        api = APIClient()
        accountant = _staff("issuer-accountant", "accountant")
        cashier = _staff("issuer-cashier", "reception")
        today = timezone.localdate()
        invoice = Invoice.objects.create(
            reference_number="INV-ISSUER-TEST", client=ClientFactory(), amount=Decimal("400000"),
            period_start=today, period_end=today, status="issued", issued_by=accountant,
        )
        payment = Payment.objects.create(invoice=invoice, amount=Decimal("400000"), method="cash",
                                         received_at=timezone.now(), recorded_by=cashier)
        api.force_authenticate(accountant)
        r = api.post(f"/api/v1/finance/payments/{payment.pk}/confirm/", {}, format="json")
        self.assertEqual(r.status_code, 422)
        self.assertEqual(r.data["error"]["code"], "FINANCE_CANNOT_CONFIRM_OWN_INVOICE")

        other = _staff("issuer-finance", "finance")
        api.force_authenticate(other)
        r = api.post(f"/api/v1/finance/payments/{payment.pk}/confirm/", {}, format="json")
        self.assertEqual(r.status_code, 200, r.data)

    def test_director_confirms_when_the_only_accountant_issued_the_invoice(self):
        api = APIClient()
        accountant = _staff("solo-accountant", "accountant")
        cashier = _staff("solo-cashier", "reception")
        director = _staff("solo-director", "director")
        today = timezone.localdate()
        invoice = Invoice.objects.create(
            reference_number="INV-SOLO-TEST", client=ClientFactory(), amount=Decimal("100000"),
            period_start=today, period_end=today, status="issued", issued_by=accountant,
        )
        payment = Payment.objects.create(invoice=invoice, amount=Decimal("100000"), method="cash",
                                         received_at=timezone.now(), recorded_by=cashier)
        api.force_authenticate(director)
        r = api.post(f"/api/v1/finance/payments/{payment.pk}/confirm/", {}, format="json")
        self.assertEqual(r.status_code, 200, r.data)

    def test_invoice_detail_shows_amount_still_recordable(self):
        api = APIClient()
        accountant = _staff("avail-accountant", "accountant")
        today = timezone.localdate()
        invoice = Invoice.objects.create(
            reference_number="INV-AVAIL-TEST", client=ClientFactory(), amount=Decimal("400000"),
            period_start=today, period_end=today, status="issued",
        )
        Payment.objects.create(invoice=invoice, amount=Decimal("300000"), method="cash", received_at=timezone.now())
        api.force_authenticate(accountant)
        r = api.get(f"/api/v1/finance/invoices/{invoice.pk}/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Decimal(r.data["pending_payments_total"]), Decimal("300000"))
        self.assertEqual(Decimal(r.data["available_to_record"]), Decimal("100000"))
