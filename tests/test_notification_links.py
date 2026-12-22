"""Every order notification to staff opens the order it is about."""
from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from clients.models import Client
from finance.models import Payment
from notifications.models import Notification
from products.models import Product
from tests.helpers import make_invoice, make_user

pytestmark = pytest.mark.django_db


def api_for(user):
    api = APIClient()
    api.force_authenticate(user)
    return api


def test_order_notifications_open_the_order():
    reception = make_user("reception")
    recipients = [
        make_user(role) for role in
        ("accountant", "finance", "production_manager", "programs_director", "station_manager", "director")
    ]
    accountant, production = recipients[0], recipients[2]
    client = Client.objects.create(client_type="company", company_name="Acme", phone_number="+256772123457")
    product = Product.objects.create(name="Morning advert", category="advertisement", default_price=1000)
    today = timezone.localdate()

    r = api_for(reception).post("/api/v1/products/enrollments/", {
        "client": str(client.pk), "product": str(product.pk), "quantity": 1,
        "booking_start": str(today), "booking_end": str(today + timedelta(days=7)),
        "frequency": "daily", "times": ["10:00"], "source": "cashier",
    }, format="json")
    assert r.status_code == 201, r.data
    url = f"/api/v1/products/enrollments/{r.data['id']}/"
    assert api_for(accountant).post(f"{url}confirm/").status_code == 200
    # Only a paid order can go to scheduling.
    Payment.objects.create(
        invoice=make_invoice(client), amount="100000.00", method="cash",
        received_at=timezone.now(), confirmed_at=timezone.now(),
    )
    r2 = api_for(production).patch(url, {"status": "ready_for_scheduling"}, format="json")
    assert r2.status_code == 200, r2.data

    for user in recipients:
        links = set(Notification.objects.filter(recipient=user).values_list("link", flat=True))
        assert links == {f"/enrollment/{r.data['id']}"}, user.username
        # The page behind the link loads for whoever was notified.
        assert api_for(user).get(url).status_code == 200


def test_notification_opens_only_for_its_recipient():
    owner, other = make_user("presenter"), make_user("presenter")
    notif = Notification.objects.create(recipient=owner, title="Studio closed", message="Until Monday.", link="/attendance")
    url = f"/api/v1/notifications/{notif.pk}/"

    r = api_for(owner).get(url)
    assert r.status_code == 200
    assert r.data["message"] == "Until Monday."
    assert r.data["link"] == "/attendance"
    assert api_for(other).get(url).status_code == 404
