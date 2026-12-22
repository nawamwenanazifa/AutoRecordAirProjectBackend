"""reports/api/views/analytics_views.py — Reporting & Analytics (§2.F)."""
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from core.utils.periods import parse_period
from reports.api.permissions import CanViewAnalytics
from reports.selectors import analytics


class AnalyticsView(APIView):
    """GET /reports/analytics/?start=&end= (YYYY-MM-DD, inclusive).
    Default: this month so far."""
    permission_classes = [CanViewAnalytics]

    def get(self, request):
        start, end = parse_period(request)
        end = end or timezone.localdate()
        start = start or end.replace(day=1)
        return Response(analytics(start=start, end=end))
