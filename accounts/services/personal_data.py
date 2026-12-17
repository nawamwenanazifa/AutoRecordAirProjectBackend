"""accounts/services/personal_data.py — everything the system holds
about one person, for a data-subject access request.

Uganda's Data Protection and Privacy Act 2019 (s.24) lets a person ask
what personal data is held about them. ``export_personal_data`` gathers
it in one JSON-ready document. Each export is itself audit-logged.

When a new model stores data about a person, add it to SOURCES so the
export stays complete (tests/test_personal_data.py checks the list).
"""
from __future__ import annotations

from django.apps import apps
from django.db import models
from django.forms.models import model_to_dict
from django.utils import timezone

# (section, "app_label.Model", field that points at the person)
SOURCES = [
    ("attendance", "hr.Attendance", "user"),
    ("leave_requests", "hr.Leave", "user"),
    ("salary_structures", "hr.SalaryStructure", "user"),
    ("payroll", "hr.PayrollLine", "employee"),
    ("performance_reviews", "hr.PerformanceReview", "user"),
    ("messages_sent", "messaging.InternalMessage", "sender"),
    ("messages_received", "messaging.InternalMessage", "recipient"),
    ("notifications", "notifications.Notification", "recipient"),
    ("activity_log", "logs.StaffActivityLog", "user"),
]

PROFILE_FIELDS = [
    "id", "username", "first_name", "last_name", "email", "phone_number", "employee_id",
    "job_title", "nationality", "is_active", "is_active_staff", "has_system_access",
    "date_joined", "last_login", "access_granted_at",
]

# Never exported: secrets, not personal data about the person.
SKIP_FIELDS = {"password", "secret", "code_hash"}


def _row(obj):
    data = {}
    for field in obj._meta.concrete_fields:
        if field.name in SKIP_FIELDS:
            continue
        value = getattr(obj, field.attname)
        if isinstance(field, models.FileField):
            value = value.name if value else None
        elif isinstance(field, models.ForeignKey):
            name = field.name
            related = getattr(obj, name, None)
            data[name] = str(related) if related is not None else None
            continue
        data[field.name] = value
    return data


def export_personal_data(*, user, actor):
    from core.models import AuditLog
    from core.services.audit import record_audit_log

    profile = {k: v for k, v in model_to_dict(user, fields=PROFILE_FIELDS).items()}
    for name in ("date_joined", "last_login", "access_granted_at"):
        profile[name] = getattr(user, name)
    profile["role"] = str(user.role) if user.role_id else None
    profile["department"] = str(user.department) if user.department_id else None

    doc = {
        "generated_at": timezone.now(),
        "subject": {"id": user.pk, "name": user.get_full_name() or user.username},
        "profile": profile,
        "two_factor_enabled": hasattr(user, "two_factor_device") and bool(user.two_factor_device.confirmed_at),
    }
    for section, model_path, field in SOURCES:
        model = apps.get_model(model_path)
        qs = model._base_manager.filter(**{field: user}).order_by("pk")
        doc[section] = [_row(o) for o in qs]

    doc["audit_trail"] = [
        {"at": a.created_at, "action": a.action, "by": a.actor_repr, "entity": a.entity, "entity_id": a.entity_id}
        for a in AuditLog.objects.filter(
            models.Q(actor_id=user.pk) | models.Q(entity="accounts.User", entity_id=str(user.pk))
        ).order_by("created_at")
    ]

    record_audit_log(
        actor=actor, action="privacy.personal_data_exported", entity="accounts.User", entity_id=user.pk,
        extra={"username": user.username, "self_service": actor == user},
    )
    return doc
