"""The client portal: a client signs in and sees their own payments,
invoices and schedule, and nothing of anybody else's."""
from datetime import timedelta
from decimal import Decimal

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import Resolver404, resolve
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Role, User
from clients.tests.factories import ClientFactory
from core.models import AuditLog
from finance.constants import InvoiceStatus
from finance.models import Refund, RefundStatus
from finance.services.payment_service import record_payment
from hr.models import Attendance
from programs.models import AirtimeSlot
from tests.helpers import make_invoice, make_program, make_user, pay, slot_window

pytestmark = pytest.mark.django_db

PASSWORD = "Bright-Harbour-42"
PORTAL = "/api/v1/portal/"


def _staff(role):
    api = APIClient()
    api.force_authenticate(make_user(role))
    return api


def _sign_in(username, password=PASSWORD):
    """Signs in for real: the checks on what a client may reach run on the token."""
    api = APIClient()
    r = api.post("/api/v1/auth/login/", {"username": username, "password": password}, format="json")
    assert r.status_code == 200, r.data
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {r.data['access']}")
    return api


def _give_login(client, username, api=None):
    api = api or _staff("director")
    return api.post(f"/api/v1/clients/{client.pk}/logins/", {"username": username, "password": PASSWORD}, format="json")


@pytest.fixture
def world(db):
    cashier, finance = make_user("reception"), make_user("finance")
    mine, other = ClientFactory(), ClientFactory()
    my_invoice = make_invoice(mine, amount="100000.00")
    paid = pay(my_invoice, "60000.00", recorder=cashier, confirmer=finance)
    waiting = record_payment(
        invoice_id=my_invoice.pk, amount=Decimal("10000"), method="cash",
        received_at=timezone.now(), actor=cashier, notes="Internal: came in late",
    )
    other_invoice = make_invoice(other, amount="500000.00")
    other_paid = pay(other_invoice, "500000.00", recorder=cashier, confirmer=finance)
    assert _give_login(mine, "acme").status_code == 201
    return {
        "mine": mine, "other": other, "my_invoice": my_invoice, "paid": paid, "waiting": waiting,
        "other_invoice": other_invoice, "other_paid": other_paid, "api": _sign_in("acme"),
    }


def test_client_sees_their_own_payment_history(world):
    r = world["api"].get(f"{PORTAL}payments/")
    assert r.status_code == 200
    rows = {row["id"]: row for row in r.data["results"]}
    assert set(rows) == {str(world["paid"].pk), str(world["waiting"].pk)}
    assert rows[str(world["paid"].pk)]["is_confirmed"] is True
    assert rows[str(world["paid"].pk)]["receipt_number"]
    assert rows[str(world["waiting"].pk)]["is_confirmed"] is False
    # Internal details are not for the client.
    assert "Internal" not in str(r.data)
    assert not {"notes", "recorded_by", "recorded_by_name", "confirmed_by_name"} & set(r.data["results"][0])


def test_summary_adds_up(world):
    r = world["api"].get(f"{PORTAL}summary/")
    assert r.data["client"]["client_code"] == world["mine"].client_code
    assert r.data["totals"] == [{
        "currency": "UGX", "billed": Decimal("100000.00"), "paid": Decimal("60000.00"),
        "awaiting": Decimal("10000.00"), "balance": Decimal("40000.00"),
    }]


def test_summary_leaves_out_drafts_and_cancelled_and_keeps_currencies_apart(world):
    draft, cancelled, dollars = (make_invoice(world["mine"], amount="700.00") for _ in range(3))
    draft.status = InvoiceStatus.DRAFT
    draft.save()
    cancelled.status = InvoiceStatus.CANCELLED
    cancelled.save()
    dollars.currency = "USD"
    dollars.save()
    totals = world["api"].get(f"{PORTAL}summary/").data["totals"]
    assert [(t["currency"], t["billed"]) for t in totals] == [("UGX", Decimal("100000.00")), ("USD", Decimal("700.00"))]
    shown = {i["id"]: i for i in world["api"].get(f"{PORTAL}invoices/").data["results"]}
    assert str(draft.pk) not in shown
    assert shown[str(cancelled.pk)]["balance"] == "0.00"
    assert shown[str(world["my_invoice"].pk)]["balance"] == "40000.00"


def test_payments_can_be_filtered(world):
    def ids(query):
        return [p["id"] for p in world["api"].get(f"{PORTAL}payments/?{query}").data["results"]]

    assert ids("confirmed=true") == [str(world["paid"].pk)]
    assert ids("confirmed=false") == [str(world["waiting"].pk)]
    assert ids("method=cheque") == []
    today = timezone.localdate()
    assert len(ids(f"date_from={today}&date_to={today}")) == 2
    assert ids(f"date_from={today + timedelta(days=1)}") == []
    # Asking for another client's invoice gives nothing, not their payments.
    assert ids(f"invoice={world['other_invoice'].pk}") == []


def test_a_paid_out_refund_is_shown(world):
    for status in (RefundStatus.PROCESSED, RefundStatus.PENDING):
        Refund.objects.create(payment=world["paid"], amount=Decimal("5000"), reason="x", status=status)
    r = world["api"].get(f"{PORTAL}payments/{world['paid'].pk}/")
    assert r.data["refunded"] == "5000.00"


def test_receipt_only_for_own_confirmed_payments(world):
    api = world["api"]
    r = api.get(f"{PORTAL}payments/{world['paid'].pk}/receipt/")
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    assert api.get(f"{PORTAL}payments/{world['waiting'].pk}/receipt/").status_code == 409
    assert api.get(f"{PORTAL}payments/{world['other_paid'].pk}/receipt/").status_code == 404


def test_other_clients_records_do_not_exist_for_this_client(world):
    for path in (f"payments/{world['other_paid'].pk}/", f"invoices/{world['other_invoice'].pk}/"):
        assert world["api"].get(PORTAL + path).status_code == 404


def test_schedule_page_works_and_shows_only_own_slots(world):
    start, end = slot_window()
    program = make_program()
    slots = [
        AirtimeSlot.objects.create(program=program, client=c, scheduled_start=start + timedelta(hours=h), scheduled_end=end + timedelta(hours=h))
        for h, c in enumerate((world["mine"], world["other"]))
    ]
    url = "/api/v1/programs/airtime-slots/"
    r = world["api"].get(url)
    assert r.status_code == 200
    assert [s["id"] for s in r.data["results"]] == [str(slots[0].pk)]
    assert world["api"].get(f"{url}?client={world['other'].pk}").data["results"] == []
    assert world["api"].get(f"{url}{slots[1].pk}/").status_code == 404
    assert world["api"].post(f"{url}book/", {}, format="json").status_code == 403


def test_client_login_cannot_reach_staff_pages(world):
    """Every address the API serves, except the few the portal needs."""
    from accounts.auth import CLIENT_PORTAL_PATHS, CLIENT_PORTAL_READ_PATHS
    from tests.test_no_open_endpoints import PUBLIC, SAMPLE_ID, _api_paths

    checked, exposed = 0, []
    for path in _api_paths():
        if path in PUBLIC or not path.startswith("/api/") or path.startswith(CLIENT_PORTAL_PATHS + CLIENT_PORTAL_READ_PATHS):
            continue
        try:
            resolve(path)
        except Resolver404:  # the sample id does not fit this address (it takes a number)
            path = path.replace(f"/logins/{SAMPLE_ID}/", "/logins/1/")
            resolve(path)
        for method in ("get", "post"):
            checked += 1
            status = getattr(world["api"], method)(path, {}, format="json").status_code
            # A signed file link carries its own permission and has none here.
            if status != 403 and not path.startswith("/api/v1/files/"):
                exposed.append((method.upper(), path, status))
    assert checked > 100
    assert exposed == []


def test_staff_do_not_use_the_portal(world):
    assert _staff("director").get(f"{PORTAL}payments/").status_code == 403


def test_a_login_without_a_client_is_told_so_and_sees_nothing(world):
    role = Role.objects.get(name="client")
    User.objects.create_user(username="loose", email="loose@example.test", password=PASSWORD, role=role, has_system_access=True)
    api = _sign_in("loose")
    r = api.get(f"{PORTAL}payments/")
    assert r.status_code == 403 and r.data["error"]["code"] == "CLIENT_NOT_LINKED"
    assert api.get("/api/v1/programs/airtime-slots/").data["results"] == []
    # Staff connect it from the client's page by entering the same username.
    assert _give_login(world["other"], "loose").status_code == 201
    api = _sign_in("loose")
    assert [p["id"] for p in api.get(f"{PORTAL}payments/").data["results"]] == [str(world["other_paid"].pk)]


def test_a_deleted_clients_login_sees_nothing(world):
    world["mine"].delete()
    assert world["api"].get(f"{PORTAL}summary/").status_code == 403


def test_who_may_give_logins(world):
    for role in ("reception", "finance", "station_manager", "presenter"):
        assert _give_login(world["other"], "nope", _staff(role)).status_code == 403
    assert _give_login(world["other"], "yes.admin", _staff("admin")).status_code == 201


def test_taken_usernames_and_weak_passwords_are_refused(world):
    staff = make_user("presenter")
    assert _give_login(world["other"], staff.username).status_code == 400
    # A login already in use by one client is never moved to another.
    assert _give_login(world["other"], "acme").status_code == 400
    assert User.objects.get(username="acme").client == world["mine"]
    weak = _staff("director").post(
        f"/api/v1/clients/{world['other'].pk}/logins/", {"username": "new.one", "password": "password"}, format="json",
    )
    assert weak.status_code == 400
    assert not User.objects.filter(username="new.one").exists()


def test_login_is_not_a_staff_member(world):
    user = User.objects.get(username="acme")
    assert user.is_active_staff is False
    director = _staff("director")
    assert "acme" not in [u["username"] for u in director.get("/api/v1/users/?page_size=100").data["results"]]
    assert "acme" not in [u["username"] for u in director.get("/api/v1/users/system-users/?page_size=100").data["results"]]
    assert "client" not in str(director.get("/api/v1/roles/").data)
    assert not Attendance.objects.filter(user=user).exists()  # signing in clocks staff in
    me = world["api"].get("/api/v1/auth/me/").data
    assert me["client"]["client_code"] == world["mine"].client_code


def test_reset_and_remove_login(world):
    director = _staff("director")
    base = f"/api/v1/clients/{world['mine'].pk}/logins/"
    login = director.get(base).data[0]
    # Only through the client the login belongs to.
    wrong = f"/api/v1/clients/{world['other'].pk}/logins/{login['id']}/remove/"
    assert director.post(wrong, {}, format="json").status_code == 404

    new = "Quiet-Meadow-77"
    assert director.post(f"{base}{login['id']}/set-password/", {"password": new}, format="json").status_code == 200
    api = _sign_in("acme", new)
    assert director.post(f"{base}{login['id']}/remove/", {"reason": "Left"}, format="json").status_code == 200
    assert api.get(f"{PORTAL}payments/").status_code == 401
    # The same username can be switched on again for the same client only.
    assert _give_login(world["other"], "acme").status_code == 400
    assert _give_login(world["mine"], "acme").status_code == 201
    _sign_in("acme")
    actions = set(AuditLog.objects.filter(entity_id=str(world["mine"].pk)).values_list("action", flat=True))
    assert {"client.login_created", "client.login_password_reset", "client.login_removed"} <= actions


def test_history_does_not_get_slower_with_more_payments(world):
    def queries(path):
        with CaptureQueriesContext(connection) as ctx:
            assert world["api"].get(PORTAL + path).status_code == 200
        return len(ctx)

    before = [queries(p) for p in ("payments/", "invoices/", "summary/")]
    cashier, finance = make_user("reception"), make_user("finance")
    for _ in range(5):
        pay(make_invoice(world["mine"]), "1000.00", recorder=cashier, confirmer=finance)
    assert [queries(p) for p in ("payments/", "invoices/", "summary/")] == before
