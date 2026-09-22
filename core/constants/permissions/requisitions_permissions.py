"""Granular permission codes for the Requisition & Authorization module."""
from django.db import models


class RequisitionPermission(models.TextChoices):
    CREATE_REQUISITION = "requisitions:create", "Create requisition"
    REVIEW_REQUISITION = "requisitions:review", "Review requisition (Finance stage)"
    APPROVE_REQUISITION = "requisitions:approve", "Approve requisition (Station Manager stage)"
    AUTHORIZE_PAYMENT = "requisitions:authorize_payment", "Authorize requisition payment (Director stage)"
    EXECUTE_PAYMENT = "requisitions:execute_payment", "Execute authorized payment (Accountant)"
    VIEW_REQUISITION_REPORTS = "requisitions:view_reports", "View requisition reports"


__all__ = ["RequisitionPermission"]