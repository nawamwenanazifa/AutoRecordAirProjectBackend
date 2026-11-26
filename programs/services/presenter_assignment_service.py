"""
programs/services/presenter_assignment_service.py
=================================================

Presenter assignment management (§2.B 'Presenter assignment').

Rules:
- A program may have at most one primary presenter at a time.
- A presenter may be assigned to a program only once.
- Setting a new primary demotes the previous primary.
- Removing an assignment is a soft-delete — history is preserved.
"""
from __future__ import annotations

from django.db import transaction

from core.exceptions import BusinessRuleViolation
from core.services.audit import record_audit_log
from programs.exceptions import (
    PresenterAssignmentNotFound,
    ProgramNotFound,
)
from programs.models import PresenterAssignment, Program


# =============================================================================
# PUBLIC OPERATIONS
# =============================================================================

@transaction.atomic
def assign_presenter(*, program_id, presenter, actor, is_primary=False):
    """Assign a presenter to a program.

    If ``is_primary=True``, any existing primary presenter for the
    program is demoted to non-primary first.

    Raises:
        ProgramNotFound
        BusinessRuleViolation — if the presenter is already assigned.
    """
    program = Program.objects.filter(pk=program_id).first()
    if program is None:
        raise ProgramNotFound()

    if PresenterAssignment.objects.filter(
        program=program, presenter=presenter
    ).exists():
        raise BusinessRuleViolation(
            message="This presenter is already assigned to the program.",
            code="PRESENTER_ALREADY_ASSIGNED",
        )

    if is_primary:
        # Demote any existing primary for this program.
        PresenterAssignment.objects.filter(
            program=program, is_primary=True
        ).update(is_primary=False, updated_by=actor)

    assignment = PresenterAssignment.objects.create(
        program=program,
        presenter=presenter,
        is_primary=is_primary,
        assigned_by=actor,
        created_by=actor,
        updated_by=actor,
    )

    record_audit_log(
        actor=actor,
        action="presenter.assigned",
        entity="programs.PresenterAssignment",
        entity_id=assignment.pk,
        extra={
            "program_id": str(program.pk),
            "presenter_id": str(presenter.pk),
            "is_primary": is_primary,
        },
    )
    return assignment


@transaction.atomic
def remove_presenter(*, assignment_id, actor):
    """Soft-delete a presenter assignment.

    Raises:
        PresenterAssignmentNotFound
    """
    assignment = PresenterAssignment.objects.filter(pk=assignment_id).first()
    if assignment is None:
        raise PresenterAssignmentNotFound()

    assignment.delete(user=actor, reason="Removed from program")

    record_audit_log(
        actor=actor,
        action="presenter.removed",
        entity="programs.PresenterAssignment",
        entity_id=assignment.pk,
        extra={"program_id": str(assignment.program_id)},
    )
    return assignment


__all__ = ["assign_presenter", "remove_presenter"]