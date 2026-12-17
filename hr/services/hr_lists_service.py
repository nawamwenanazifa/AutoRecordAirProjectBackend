"""
hr/services/hr_lists_service.py
===============================

Writes for the lists HR keeps under Settings: employee types and PAYE
bands. Every change is audited. An employee type still given to an
employee cannot be removed (move those employees first), so no
employee is left pointing at a deleted type.
"""
from __future__ import annotations

from django.db import transaction

from core.exceptions import BusinessRuleViolation, NotFound
from core.services.audit import record_audit_log
from hr.models import EmployeeType, PayeBand


def _clean_name(name):
    name = (name or "").strip()
    if not name:
        raise BusinessRuleViolation(message="Give the employee type a name.", code="HR_TYPE_NAME_REQUIRED")
    return name


def _assert_name_free(name, exclude_pk=None):
    qs = EmployeeType.objects.filter(name__iexact=name)
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    if qs.exists():
        raise BusinessRuleViolation(
            message=f"There is already an employee type called “{name}”.", code="HR_TYPE_DUPLICATE",
        )


@transaction.atomic
def create_employee_type(*, actor, name, description=""):
    name = _clean_name(name)
    _assert_name_free(name)
    row = EmployeeType.objects.create(
        name=name, description=description or "", created_by=actor, updated_by=actor,
    )
    record_audit_log(actor=actor, action="hr.employee_type.created", entity="hr.EmployeeType",
                     entity_id=row.pk, extra={"name": name})
    return row


@transaction.atomic
def update_employee_type(*, actor, type_id, name=None, description=None):
    row = EmployeeType.objects.filter(pk=type_id).first()
    if row is None:
        raise NotFound(message="No employee type with that id.")
    if name is not None:
        name = _clean_name(name)
        _assert_name_free(name, exclude_pk=row.pk)
        row.name = name
    if description is not None:
        row.description = description
    row.updated_by = actor
    row.save()
    record_audit_log(actor=actor, action="hr.employee_type.updated", entity="hr.EmployeeType",
                     entity_id=row.pk, extra={"name": row.name})
    return row


@transaction.atomic
def delete_employee_type(*, actor, type_id):
    row = EmployeeType.objects.filter(pk=type_id).first()
    if row is None:
        raise NotFound(message="No employee type with that id.")
    in_use = row.employees.count()
    if in_use:
        raise BusinessRuleViolation(
            message=f"{in_use} employee(s) have this type. Give them another type first.",
            code="HR_TYPE_IN_USE",
        )
    row.delete(user=actor)
    record_audit_log(actor=actor, action="hr.employee_type.deleted", entity="hr.EmployeeType",
                     entity_id=row.pk, extra={"name": row.name})


@transaction.atomic
def save_paye_band(*, actor, band_id=None, **fields):
    if band_id:
        band = PayeBand.objects.filter(pk=band_id).first()
        if band is None:
            raise NotFound(message="No PAYE band with that id.")
        for key, value in fields.items():
            setattr(band, key, value)
        band.updated_by = actor
    else:
        band = PayeBand(created_by=actor, updated_by=actor, **fields)
    if band.upper_bound is not None and band.upper_bound <= band.lower_bound:
        raise BusinessRuleViolation(
            message="“To” must be more than “From”, or left empty for no upper limit.",
            code="HR_PAYE_BAND_RANGE",
        )
    band.save()
    record_audit_log(
        actor=actor, action="hr.paye_band.saved", entity="hr.PayeBand", entity_id=band.pk,
        extra={"nationality": band.nationality, "from": str(band.lower_bound),
               "to": str(band.upper_bound), "rate": str(band.rate_percent)},
    )
    return band


@transaction.atomic
def delete_paye_band(*, actor, band_id):
    band = PayeBand.objects.filter(pk=band_id).first()
    if band is None:
        raise NotFound(message="No PAYE band with that id.")
    band.delete(user=actor)
    record_audit_log(actor=actor, action="hr.paye_band.deleted", entity="hr.PayeBand",
                     entity_id=band.pk, extra={"nationality": band.nationality})


__all__ = [
    "create_employee_type",
    "delete_employee_type",
    "delete_paye_band",
    "save_paye_band",
    "update_employee_type",
]
