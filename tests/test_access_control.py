"""
Who may call what (spec §4 RBAC, Requisition §5).

A presenter is the lowest role: every money-moving or approving
endpoint must refuse them with 403 before looking at the record.
"""
import uuid

import pytest
from rest_framework.test import APIClient

from tests.helpers import make_user

FAKE = str(uuid.uuid4())

# (method, path) that a presenter must never reach.
PRESENTER_FORBIDDEN = [
    ("post", f"/api/v1/requisitions/{FAKE}/finance_receive/"),
    ("post", f"/api/v1/requisitions/{FAKE}/finance_forward_to_sm/"),
    ("post", f"/api/v1/requisitions/{FAKE}/sm_approve/"),
    ("post", f"/api/v1/requisitions/{FAKE}/sm_decline/"),
    ("post", f"/api/v1/requisitions/{FAKE}/finance_send_to_director/"),
    ("post", f"/api/v1/requisitions/{FAKE}/director_authorize/"),
    ("post", f"/api/v1/requisitions/{FAKE}/director_decline/"),
    ("post", f"/api/v1/requisitions/{FAKE}/execute_payment/"),
    ("post", f"/api/v1/requisitions/{FAKE}/close/"),
    ("post", "/api/v1/finance/invoices/issue/"),
    ("post", "/api/v1/finance/payments/record/"),
    ("post", f"/api/v1/finance/payments/{FAKE}/confirm/"),
    ("get", "/api/v1/finance/payments/"),
    ("post", "/api/v1/finance/refunds/"),
    ("post", f"/api/v1/finance/refunds/{FAKE}/approve/"),
    ("post", f"/api/v1/finance/refunds/{FAKE}/authorize/"),
    ("post", f"/api/v1/finance/refunds/{FAKE}/process/"),
    ("post", f"/api/v1/finance/purchase-orders/{FAKE}/authorize/"),
    ("post", f"/api/v1/finance/purchase-orders/{FAKE}/receive_payment/"),
    ("post", "/api/v1/finance/petty-cash-funds/"),
    ("post", f"/api/v1/finance/petty-cash-funds/{FAKE}/replenish/"),
    ("post", f"/api/v1/finance/petty-cash-funds/{FAKE}/add_expense/"),
    ("get", "/api/v1/finance/reports/income-statement/"),
    ("get", "/api/v1/finance/reports/cashbook/"),
    ("get", "/api/v1/reports/financial/top-clients/"),
    ("post", "/api/v1/clients/"),
    ("post", f"/api/v1/clients/{FAKE}/blacklist/"),
    ("delete", f"/api/v1/clients/{FAKE}/"),
    ("post", "/api/v1/departments/"),
    ("post", "/api/v1/permissions/toggle/"),
    ("get", "/api/v1/permissions/"),
    ("post", f"/api/v1/programs/clearance/{FAKE}/approve/"),
    ("post", f"/api/v1/programs/{FAKE}/approve/"),
    ("post", f"/api/v1/programs/{FAKE}/reject/"),
    ("post", f"/api/v1/programs/airtime-slots/{FAKE}/clear/"),
    ("post", "/api/v1/products/"),
    ("post", f"/api/v1/products/enrollments/{FAKE}/ready_for_scheduling/"),
    ("get", "/api/v1/logs/audit/"),
    ("get", "/api/v1/logs/staff-activity/"),
]


@pytest.mark.django_db
@pytest.mark.parametrize("method,path", PRESENTER_FORBIDDEN)
def test_presenter_is_refused(method, path):
    client = APIClient()
    client.force_authenticate(make_user("presenter"))
    response = getattr(client, method)(path, {}, format="json")
    assert response.status_code == 403, (method, path, response.status_code)


@pytest.mark.django_db
@pytest.mark.parametrize("role,path,allowed", [
    ("finance", f"/api/v1/requisitions/{FAKE}/finance_receive/", True),
    ("station_manager", f"/api/v1/requisitions/{FAKE}/finance_receive/", False),
    ("station_manager", f"/api/v1/requisitions/{FAKE}/sm_approve/", True),
    ("finance", f"/api/v1/requisitions/{FAKE}/sm_approve/", False),
    ("director", f"/api/v1/requisitions/{FAKE}/director_authorize/", True),
    ("station_manager", f"/api/v1/requisitions/{FAKE}/director_authorize/", False),
    ("accountant", f"/api/v1/requisitions/{FAKE}/execute_payment/", True),
    ("director", f"/api/v1/requisitions/{FAKE}/execute_payment/", False),
])
def test_each_requisition_step_belongs_to_one_department(role, path, allowed):
    client = APIClient()
    client.force_authenticate(make_user(role))
    status = client.post(path, {}, format="json").status_code
    # Allowed roles get past the permission check and hit the missing record.
    assert (status != 403) is allowed, (role, path, status)


@pytest.mark.django_db
def test_superuser_passes_role_checks():
    from accounts.models import User

    su = User.objects.create_superuser(username="root", email="root@example.test", password="StrongPass!234")
    client = APIClient()
    client.force_authenticate(su)
    assert client.get("/api/v1/logs/audit/").status_code == 200


@pytest.mark.django_db
def test_permission_override_is_applied_and_audited():
    from core.models import AuditLog

    admin = make_user("admin")
    target = make_user("presenter")
    client = APIClient()
    client.force_authenticate(admin)
    response = client.post(
        "/api/v1/permissions/toggle/",
        {"user_id": target.pk, "permission_code": "programs.create_program", "granted": True},
        format="json",
    )
    assert response.status_code == 200, response.data
    target.refresh_from_db()
    assert "programs.create_program" in target.compiled_permissions
    assert AuditLog.objects.filter(action="user_permission.granted", entity_id=str(target.pk)).exists()


@pytest.mark.django_db
def test_admin_cannot_change_own_permissions():
    admin = make_user("admin")
    client = APIClient()
    client.force_authenticate(admin)
    response = client.post(
        "/api/v1/permissions/toggle/",
        {"user_id": admin.pk, "permission_code": "programs.create_program", "granted": True},
        format="json",
    )
    assert response.status_code == 403
