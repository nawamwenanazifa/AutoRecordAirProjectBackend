from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Role
from clients.constants import ClientStatus, ClientType
from clients.models import Client
from core.constants.choices import ApprovalStatus, Frequency, PaymentMethod
from finance.models import Invoice, Payment
from programs.models import Program, ProgramCategory


@pytest.mark.django_db
def test_schedule_api_saves_presenter_id_and_ad_copy():
    user_model = get_user_model()
    schedule_role, _ = Role.objects.get_or_create(
        name="programs_director",
        defaults={"can_view": True, "can_approve": True},
    )
    schedule_role.can_approve = True
    schedule_role.save(update_fields=["can_approve"])
    scheduler = user_model.objects.create_user(
        username="schedule-director",
        email="schedule-director@example.com",
        password="StrongPass!234",
        role=schedule_role,
    )
    presenter_role, _ = Role.objects.get_or_create(name="presenter")
    presenter = user_model.objects.create_user(
        username="presenter-one",
        email="presenter-one@example.com",
        first_name="Presenter",
        last_name="One",
        password="StrongPass!234",
        role=presenter_role,
    )
    category = ProgramCategory.objects.create(name="Schedule API category")
    program = Program.objects.create(
        name="Schedule API program",
        category=category,
        frequency=Frequency.DAILY,
        amount=Decimal("100.00"),
        duration_minutes=30,
        approval_status=ApprovalStatus.APPROVED,
    )
    client = Client.objects.create(
        client_type=ClientType.COMPANY,
        company_name="Schedule API client",
        phone_number="+256700000001",
        status=ClientStatus.ACTIVE,
    )
    start = timezone.now() + timedelta(days=30)
    invoice = Invoice.objects.create(
        reference_number="INV-SCHEDULE-API-TEST",
        client=client,
        amount=Decimal("100.00"),
        period_start=start.date(),
        period_end=(start + timedelta(days=1)).date(),
    )
    Payment.objects.create(
        invoice=invoice,
        amount=Decimal("100.00"),
        method=PaymentMethod.CASH,
        received_at=timezone.now(),
        confirmed_at=timezone.now(),
    )

    api_client = APIClient()
    api_client.force_authenticate(user=scheduler)
    presenter_response = api_client.get("/api/v1/users/presenters/")
    assert presenter_response.status_code == 200
    assert presenter_response.data == [{
        "id": presenter.pk,
        "first_name": "Presenter",
        "last_name": "One",
        "username": "presenter-one",
    }]

    response = api_client.post(
        "/api/v1/programs/airtime-slots/schedule/",
        {
            "program": str(program.pk),
            "client": str(client.pk),
            "scheduled_start": start.isoformat(),
            "scheduled_end": (start + timedelta(hours=1)).isoformat(),
            "presenter": presenter.pk,
            "ad_copy": "Read this sponsored message.",
        },
        format="json",
    )

    assert response.status_code == 201, response.data
    assert response.data["presenter"] == presenter.pk
    assert response.data["ad_copy"] == "Read this sponsored message."
