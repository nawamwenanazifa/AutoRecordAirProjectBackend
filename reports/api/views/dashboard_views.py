"""
reports/api/views/dashboard_views.py
====================================

GET /api/v1/reports/dashboard/?days=1|7|30|90

One read-only payload for every role dashboard. Any signed-in staff
member may call it; what comes back is cut to their capabilities in
reports.selectors.dashboard_selectors (a section is left out entirely
when the user may not see that area).
"""
from rest_framework.response import Response
from rest_framework.views import APIView

from core.permissions import IsAuthenticatedAndActive
from reports.selectors.dashboard_selectors import dashboard_overview


class DashboardOverviewView(APIView):
    permission_classes = [IsAuthenticatedAndActive]

    def get(self, request):
        return Response(dashboard_overview(request.user, request.query_params.get("days")))
