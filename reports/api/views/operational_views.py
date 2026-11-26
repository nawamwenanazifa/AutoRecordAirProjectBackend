"""
reports/api/views/operational_views.py
======================================

Operational reports (§2.F). Read-only. Every endpoint takes
`start` and `end` query params (ISO date or datetime).
"""
from datetime import datetime, timedelta, time

from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime

from reports.api.permissions import CanViewOperationalReports
from reports.selectors import (
    airtime_utilization,
    department_performance,
    presenter_activity,
    programs_scheduled_per_period,
)


def _parse_range(request, default_days=30):
    """Return (start, end) as aware datetimes from query params."""
    start_raw = request.query_params.get("start")
    end_raw = request.query_params.get("end")

    end = None
    if end_raw:
        end = parse_datetime(end_raw)
        if not end:
            d = parse_date(end_raw)
            if d:
                end = timezone.make_aware(datetime.combine(d, time.min))
    if not end:
        end = timezone.now()

    start = None
    if start_raw:
        start = parse_datetime(start_raw)
        if not start:
            d = parse_date(start_raw)
            if d:
                start = timezone.make_aware(datetime.combine(d, time.min))
    if not start:
        start = end - timedelta(days=default_days)

    return start, end


class OperationalReportsViewSet(viewsets.ViewSet):
    """No list/retrieve — this viewset is a container of report actions."""
    permission_classes = [CanViewOperationalReports]

    @action(detail=False, methods=["get"], url_path="programs-scheduled")
    def programs_scheduled(self, request):
        start, end = _parse_range(request)
        return Response({
            "start": start,
            "end": end,
            "data": programs_scheduled_per_period(start=start, end=end),
        })

    @action(detail=False, methods=["get"], url_path="airtime-utilization")
    def utilization(self, request):
        start, end = _parse_range(request)
        return Response({
            "start": start,
            "end": end,
            **airtime_utilization(start=start, end=end),
        })

    @action(detail=False, methods=["get"], url_path="presenter-activity")
    def presenter_activity_report(self, request):
        start, end = _parse_range(request)
        return Response({
            "start": start,
            "end": end,
            "data": presenter_activity(start=start, end=end),
        })

    @action(detail=False, methods=["get"], url_path="department-performance")
    def dept_performance(self, request):
        start, end = _parse_range(request)
        return Response({
            "start": start,
            "end": end,
            "data": department_performance(start=start, end=end),
        })