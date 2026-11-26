"""reports/api/views/financial_views.py — Financial analytics endpoints."""
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from reports.api.permissions import CanViewFinancialReports
from reports.api.views.operational_views import _parse_range
from reports.selectors import (
    department_cost_vs_revenue,
    monthly_revenue,
    outstanding_balances,
    payment_method_breakdown,
    top_clients_by_revenue,
    top_revenue_generating_programs,
)


class FinancialReportsViewSet(viewsets.ViewSet):
    permission_classes = [CanViewFinancialReports]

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