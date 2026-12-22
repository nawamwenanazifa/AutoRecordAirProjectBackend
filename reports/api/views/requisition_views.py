"""reports/api/views/requisition_views.py — Requisition reports (Requisition spec §10)."""
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from core.utils.periods import parse_period
from reports.api.permissions import CanViewFinancialReports
from reports.selectors import requisition_reports


class RequisitionReportsView(APIView):
    """GET /reports/requisitions/?start=&end= (YYYY-MM-DD, inclusive).
    Default: this month so far."""
    permission_classes = [CanViewFinancialReports]

    def get(self, request):
        start, end = parse_period(request)
        end = end or timezone.localdate()
        start = start or end.replace(day=1)
        return Response(requisition_reports(start=start, end=end))
