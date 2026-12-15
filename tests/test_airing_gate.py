"""
"No program airs without payment confirmation, Director approval and
clearance" (spec §2.E, §7). Uses the real Finance checker.
"""
from decimal import Decimal

import pytest
from django.utils import timezone

from clients.constants import ClientStatus
from clients.tests.factories import ClientFactory
from finance.models import Refund, RefundStatus
from programs.exceptions import ClientNotActive, PaymentGateNotSatisfied
from programs.services import clear_airtime_slot, create_airtime_slot, log_airtime_completion
from tests.helpers import make_invoice, make_program, make_user, pay, slot_window


@pytest.fixture
def people(db):
    return {
        "desk": make_user("reception"),
        "finance": make_user("finance"),
        "pd": make_user("programs_director"),
    }


def _schedule(program, client, actor):
    start, end = slot_window()
    return create_airtime_slot(
        program_id=program.pk, client_id=client.pk,
        scheduled_start=start, scheduled_end=end, actor=actor,
    )


@pytest.mark.django_db
def test_partial_payment_does_not_clear_airtime(people):
    client, program = ClientFactory(), make_program()
    invoice = make_invoice(client, amount="100000.00")
    pay(invoice, "40000.00", recorder=people["desk"], confirmer=people["finance"])
    with pytest.raises(PaymentGateNotSatisfied):
        _schedule(program, client, people["pd"])


@pytest.mark.django_db
def test_unconfirmed_payment_does_not_count(people):
    from finance.services.payment_service import record_payment

    client, program = ClientFactory(), make_program()
    invoice = make_invoice(client)
    record_payment(invoice_id=invoice.pk, amount=Decimal("100000.00"), method="cash",
                   received_at=timezone.now(), actor=people["desk"])
    with pytest.raises(PaymentGateNotSatisfied):
        _schedule(program, client, people["pd"])


@pytest.mark.django_db
def test_full_payment_schedules_clears_and_logs(people):
    client, program = ClientFactory(), make_program()
    invoice = make_invoice(client)
    pay(invoice, "100000.00", recorder=people["desk"], confirmer=people["finance"])
    slot = _schedule(program, client, people["pd"])
    clear_airtime_slot(slot_id=slot.pk, actor=people["pd"])
    slot = log_airtime_completion(slot_id=slot.pk, actor=people["pd"])
    assert slot.completion_logged_at is not None


@pytest.mark.django_db
def test_invoice_for_another_program_does_not_count(people):
    client, program, other = ClientFactory(), make_program(), make_program()
    invoice = make_invoice(client, program=other)
    pay(invoice, "100000.00", recorder=people["desk"], confirmer=people["finance"])
    with pytest.raises(PaymentGateNotSatisfied):
        _schedule(program, client, people["pd"])


@pytest.mark.django_db
def test_refund_after_scheduling_blocks_clearance(people):
    client, program = ClientFactory(), make_program()
    invoice = make_invoice(client)
    payment = pay(invoice, "100000.00", recorder=people["desk"], confirmer=people["finance"])
    slot = _schedule(program, client, people["pd"])
    Refund.objects.create(payment=payment, amount=Decimal("50000.00"), reason="Cancelled half",
                          status=RefundStatus.PROCESSED)
    with pytest.raises(PaymentGateNotSatisfied):
        clear_airtime_slot(slot_id=slot.pk, actor=people["pd"])


@pytest.mark.django_db
def test_suspended_client_cannot_be_logged_as_aired(people):
    client, program = ClientFactory(), make_program()
    invoice = make_invoice(client)
    pay(invoice, "100000.00", recorder=people["desk"], confirmer=people["finance"])
    slot = _schedule(program, client, people["pd"])
    clear_airtime_slot(slot_id=slot.pk, actor=people["pd"])
    client.status = ClientStatus.SUSPENDED
    client.save()
    with pytest.raises(ClientNotActive):
        log_airtime_completion(slot_id=slot.pk, actor=people["pd"])


@pytest.mark.django_db
def test_presenter_can_only_log_own_slot(people):
    from rest_framework.test import APIClient

    client, program = ClientFactory(), make_program()
    invoice = make_invoice(client)
    pay(invoice, "100000.00", recorder=people["desk"], confirmer=people["finance"])
    slot = _schedule(program, client, people["pd"])
    clear_airtime_slot(slot_id=slot.pk, actor=people["pd"])
    api = APIClient()
    api.force_authenticate(make_user("presenter"))
    response = api.post(f"/api/v1/programs/airtime-slots/{slot.pk}/complete/", {}, format="json")
    assert response.status_code == 403


@pytest.mark.django_db
def test_program_level_payment_flag_is_retired(people):
    from rest_framework.test import APIClient

    program = make_program(approved=False)
    api = APIClient()
    api.force_authenticate(people["pd"])
    url = f"/api/v1/programs/clearance/{program.pk}/approve/"
    assert api.post(url, {"action": "confirm_payment"}, format="json").status_code == 410
    approved = api.post(url, {"action": "director_approve"}, format="json")
    assert approved.status_code == 200, approved.data
    assert approved.data["approval_status"] == "approved"


@pytest.mark.django_db
def test_pending_payments_cannot_exceed_invoice(people):
    from finance.exceptions import PaymentExceedsInvoice
    from finance.services.payment_service import record_payment

    invoice = make_invoice(ClientFactory(), amount="100000.00")
    record_payment(invoice_id=invoice.pk, amount=Decimal("80000.00"), method="cash",
                   received_at=timezone.now(), actor=people["desk"])
    with pytest.raises(PaymentExceedsInvoice):
        record_payment(invoice_id=invoice.pk, amount=Decimal("30000.00"), method="cash",
                       received_at=timezone.now(), actor=people["desk"])
