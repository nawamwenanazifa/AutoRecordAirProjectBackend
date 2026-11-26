"""reports/api/views/requisition_views.py — Requisition reports (§10)."""
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from reports.api.permissions import CanViewFinancialReports
from reports.api.views.operational_views import _parse_range
from reports.selectors import (
    approved_vs_declined_rate,
    average_approval_time,
    director_authorized_payments,
    monthly_expenditure,
    pending_approvals,
    requisitions_by_department,
)


class RequisitionReportsViewSet(viewsets.ViewSet):
    permission_classes = [CanViewFinancialReports]

    @action(detail=False, methods=["get"], url_path="by-department")
    def by_department(self, request):
        start, end = _parse_range(request)
        return Response({
            "start": start, "end": end,
            "data": requisitions_by_department(start=start.date(), end=end.date()),
        })

    @action(detail=False, methods=["get"], url_path="approval-rate")
    def approval_rate(self, request):
        start, end = _parse_range(request)
        return Response({
            "start": start, "end": end,
            **approved_vs_declined_rate(start=start.date(), end=end.date()),
        })

    @action(detail=False, methods=["get"], url_path="average-approval-time")
    def avg_time(self, request):
        start, end = _parse_range(request)
        return Response({
            "start": start, "end": end,
            **average_approval_time(start=start.date(), end=end.date()),
        })

    @action(detail=False, methods=["get"], url_path="pending")
    def pending(self, request):
        return Response(pending_approvals())

    @action(detail=False, methods=["get"], url_path="monthly-expenditure")
    def expenditure(self, request):
        start, end = _parse_range(request)
        return Response({
            "start": start, "end": end,
            "data": monthly_expenditure(start=start.date(), end=end.date()),
        })

    @action(detail=False, methods=["get"], url_path="director-authorized")
    def director_authorized(self, request):
        start, end = _parse_range(request)
        return Response({
            "start": start, "end": end,
            "data": director_authorized_payments(start=start.date(), end=end.date()),
        })