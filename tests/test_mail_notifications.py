"""New Internal Mail notifies whoever it is for, and the notification opens it."""
import pytest
from rest_framework.test import APIClient

from accounts.models import Department
from messaging.models import InternalMessage
from notifications.models import Notification
from outbox.models import OutboundMessage
from tests.helpers import make_user

pytestmark = pytest.mark.django_db
URL = "/api/v1/messaging/"


def api_for(user):
    api = APIClient()
    api.force_authenticate(user)
    return api


@pytest.fixture
def dept():
    return Department.objects.create(name="Mail test department", code="MTD")


def test_department_mail_notifies_its_members_and_opens(dept):
    sender = make_user("reception", department=dept)
    members = [make_user("presenter", department=dept), make_user("finance", department=dept)]
    make_user("presenter", department=dept, is_active=False)
    outsider = make_user("presenter")

    r = api_for(sender).post(URL, {"department": str(dept.pk), "subject": "Studio rota", "body": "See Monday."})
    assert r.status_code == 201, r.data

    notes = Notification.objects.all()
    assert {n.recipient_id for n in notes} == {u.pk for u in members}
    assert {n.link for n in notes} == {f"/messages/{r.data['id']}"}
    assert notes[0].message == "Studio rota"
    assert not OutboundMessage.objects.exists()

    url = f"{URL}{r.data['id']}/"
    for user in [sender, *members]:
        assert api_for(user).get(url).data["body"] == "See Monday."
    assert api_for(outsider).get(url).status_code == 404

    # Still opens after a colleague moved the department's copy to the trash.
    assert api_for(members[0]).post(f"{url}delete_message/").status_code == 200
    assert api_for(members[1]).get(url).status_code == 200


def test_mail_to_one_person_notifies_only_them():
    sender, recipient = make_user("reception"), make_user("finance")
    make_user("finance")
    r = api_for(sender).post(URL, {"recipient": str(recipient.pk), "subject": "Hi", "body": "Call me."})
    assert r.status_code == 201, r.data
    assert [n.recipient_id for n in Notification.objects.all()] == [recipient.pk]


def test_sender_can_move_sent_mail_to_trash():
    sender, recipient = make_user("reception"), make_user("finance")
    mail = InternalMessage.objects.create(sender=sender, recipient=recipient, subject="Hi", body="x")
    assert api_for(sender).post(f"{URL}{mail.pk}/delete_message/").status_code == 200
    mail.refresh_from_db()
    assert mail.sender_deleted and not mail.recipient_deleted
