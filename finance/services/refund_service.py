"""
finance/services/refund_service.py
===================================
Refund workflow with strict Maker-Checker segregation.
"""
from django.utils import timezone
from django.core.exceptions import ValidationError
from finance.models import Refund, RefundStatus, Payment


def create_refund_request(*, payment_id, amount, reason, actor):
    """The Maker: Creates a refund request. Does NOT approve it."""
    payment = Payment.objects.get(id=payment_id)
    
    # Validation
    if amount > payment.amount:
        raise ValidationError("Refund amount cannot exceed the original payment amount.")
    
    if not payment.confirmed_at:
        raise ValidationError("Cannot refund an unconfirmed payment.")
    
    refund = Refund.objects.create(
        payment=payment,
        amount=amount,
        reason=reason,
        requested_by=actor,
        status=RefundStatus.PENDING,
    )
    return refund


def approve_refund(*, refund_id, actor):
    """The Checker: Approves a refund. Cannot be the same person who requested it."""
    refund = Refund.objects.get(id=refund_id)
    
    if refund.status != RefundStatus.PENDING:
        raise ValidationError("Only pending refunds can be approved.")
    
    # CRITICAL: Segregation of Duties
    if refund.requested_by and refund.requested_by.id == actor.id:
        raise ValidationError("You cannot approve a refund you requested yourself. (Maker-Checker rule)")
    
    refund.status = RefundStatus.APPROVED
    refund.approved_by = actor
    refund.approved_at = timezone.now()
    refund.save()
    return refund


def reject_refund(*, refund_id, actor, reason):
    """The Checker: Rejects a refund."""
    refund = Refund.objects.get(id=refund_id)
    
    if refund.status != RefundStatus.PENDING:
        raise ValidationError("Only pending refunds can be rejected.")
    
    if refund.requested_by and refund.requested_by.id == actor.id:
        raise ValidationError("You cannot reject a refund you requested yourself.")
    
    refund.status = RefundStatus.REJECTED
    refund.approved_by = actor
    refund.approved_at = timezone.now()
    refund.rejection_reason = reason
    refund.save()
    return refund


def process_refund(*, refund_id, actor):
    """Marks the refund as paid out (money physically returned to client)."""
    refund = Refund.objects.get(id=refund_id)
    
    if refund.status != RefundStatus.APPROVED:
        raise ValidationError("Only approved refunds can be processed.")
    
    refund.status = RefundStatus.PROCESSED
    refund.processed_at = timezone.now()
    refund.processed_by = actor
    refund.save()
    return refund