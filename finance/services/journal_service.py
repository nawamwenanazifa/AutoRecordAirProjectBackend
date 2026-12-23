"""Journal entries: one person records, another approves (as with every other
movement of money). Only a posted entry counts in the books."""
from django.db import transaction
from django.utils import timezone

from core.exceptions import BusinessRuleViolation, ConflictError, NotFound, ValidationError
from core.services.audit import record_audit_log
from core.services.identifiers import generate_reference_number
from finance.models import JournalEntry, JournalLine, JournalStatus


@transaction.atomic
def record_journal_entry(*, date, description, lines, actor):
    """``lines`` holds dicts of ``account``, ``debit`` and ``credit``."""
    if len(lines) < 2:
        raise ValidationError(message="An entry needs at least two lines.")
    if any((line["debit"] > 0) == (line["credit"] > 0) for line in lines):
        raise ValidationError(message="Each line needs either a debit or a credit.")
    debit, credit = sum(line["debit"] for line in lines), sum(line["credit"] for line in lines)
    if debit != credit:
        raise ValidationError(message=(
            f"The entry does not balance: debits are {debit:,.2f} and credits are {credit:,.2f}."
        ))
    entry = JournalEntry.objects.create(
        reference_number=generate_reference_number("JNL", JournalEntry),
        date=date, description=description, created_by=actor, updated_by=actor,
    )
    JournalLine.objects.bulk_create([JournalLine(entry=entry, **line) for line in lines])
    record_audit_log(
        actor=actor, action="journal.recorded", entity="finance.JournalEntry", entity_id=entry.pk,
        extra={"reference_number": entry.reference_number, "description": description, "amount": debit},
    )
    return entry


@transaction.atomic
def decide_journal_entry(*, entry_id, approve, actor):
    entry = JournalEntry.objects.select_for_update().filter(pk=entry_id).first()
    if entry is None:
        raise NotFound(message="No journal entry found with the given ID.")
    if entry.status != JournalStatus.PENDING:
        raise ConflictError(message=f"This entry is already {entry.get_status_display().lower()}.")
    if entry.created_by_id == actor.pk:
        raise BusinessRuleViolation(
            message="Someone else has to approve or reject an entry you recorded.", code="JOURNAL_SELF_APPROVAL",
        )
    entry.status = JournalStatus.POSTED if approve else JournalStatus.REJECTED
    entry.decided_by, entry.decided_at, entry.updated_by = actor, timezone.now(), actor
    entry.save(update_fields=["status", "decided_by", "decided_at", "updated_by", "updated_at"])
    record_audit_log(
        actor=actor, action=f"journal.{entry.status}", entity="finance.JournalEntry", entity_id=entry.pk,
        extra={"reference_number": entry.reference_number},
    )
    return entry


__all__ = ["decide_journal_entry", "record_journal_entry"]
