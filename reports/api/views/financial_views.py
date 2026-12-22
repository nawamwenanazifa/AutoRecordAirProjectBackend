"""reports/api/views/financial_views.py — Financial analytics endpoints."""
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from core.utils.periods import parse_period
from reports.api.permissions import CanViewFinancialReports
from reports.api.views.operational_views import _parse_range
from reports.selectors import (
    audit_reports,
    department_cost_vs_revenue,
    monthly_revenue,
    outstanding_balances,
    payment_method_breakdown,
    periodic_report,
    top_clients_by_revenue,
    top_revenue_generating_programs,
)


class FinancialReportsViewSet(viewsets.ViewSet):
    permission_classes = [CanViewFinancialReports]

    @action(detail=False, methods=["get"], url_path="audit-reports")
    def audit(self, request):
        """?start=&end= (YYYY-MM-DD, inclusive). Default: this month so far."""
        start, end = parse_period(request)
        end = end or timezone.localdate()
        start = start or end.replace(day=1)
        return Response(audit_reports(start=start, end=end))

    @action(detail=False, methods=["get"], url_path="periodic")
    def periodic(self, request):
        """?year=2026&by=month|quarter. Default: this year by month."""
        raw = request.query_params.get("year") or str(timezone.localdate().year)
        if not raw.isdecimal() or not 2000 <= int(raw) <= 2100:
            raise ValidationError({"year": "Enter a year, for example 2026."})
        by = request.query_params.get("by") or "month"
        if by not in {"month", "quarter"}:
            raise ValidationError({"by": "Choose month or quarter."})
        return Response(periodic_report(year=int(raw), by=by))

    @action(detail=False, methods=["get"], url_path="monthly-revenue")
    def revenue_by_month(self, request):
        start, end = _parse_range(request)
        return Response({
            "start": start,
            "end": end,
            "data": monthly_revenue(start=start, end=end),
        })

    @action(detail=False, methods=["get"], url_path="top-clients")
    def top_clients(self, request):
        start, end = _parse_range(request)
        return Response({
            "start": start,
            "end": end,
            "data": top_clients_by_revenue(start=start, end=end),
        })

    @action(detail=False, methods=["get"], url_path="top-programs")
    def top_programs(self, request):
        start, end = _parse_range(request)
        return Response({
            "start": start,
            "end": end,
            "data": top_revenue_generating_programs(start=start, end=end),
        })

    @action(detail=False, methods=["get"], url_path="payment-methods")
    def payment_methods(self, request):
        start, end = _parse_range(request)
        return Response({
            "start": start,
            "end": end,
            "data": payment_method_breakdown(start=start, end=end),
        })

    @action(detail=False, methods=["get"], url_path="outstanding-balances")
    def outstanding(self, request):
        return Response({"data": outstanding_balances()})

    @action(detail=False, methods=["get"], url_path="department-cost-vs-revenue")
    def dept_cost(self, request):
        start, end = _parse_range(request)
        return Response({
            "start": start,
            "end": end,
            "data": department_cost_vs_revenue(start=start, end=end),
        })