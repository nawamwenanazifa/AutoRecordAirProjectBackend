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
from rest_framework.views import APIView
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from django.db.models import Sum, Count

from reports.api.permissions import CanViewOperationalReports
from reports.selectors import (
    airtime_utilization,
    department_performance,
    presenter_activity,
    programs_scheduled_per_period,
)

# Import models for Dashboard Stats
from finance.models import Payment, PurchaseOrder, Invoice, Expense
from requisitions.constants import RequisitionStatus
from requisitions.models import Requisition
from hr.models import Leave
from clients.models import Client
from programs.models import Program, PresenterAssignment

# Import models for Production Stats
from products.models import Enrollment
from programs.models import AirtimeSlot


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


# Requisitions have no 'pending' status: these are the ones waiting on a
# reviewer (submitted, but not yet paid or declined).
_AWAITING_REVIEW = (
    RequisitionStatus.SUBMITTED,
    RequisitionStatus.UNDER_FINANCE_REVIEW,
    RequisitionStatus.SENT_TO_STATION_MANAGER,
    RequisitionStatus.APPROVED_BY_STATION_MANAGER,
    RequisitionStatus.SENT_TO_DIRECTOR,
    RequisitionStatus.AUTHORIZED,
)


class DashboardStatsView(APIView):
    """
    Real-time statistics for the dashboard:
    - Pending approvals count
    - Daily revenue for the last 7 days
    """
    # Station-wide numbers: management only. Role dashboards use
    # /reports/dashboard/, which is cut to each user's capabilities.
    permission_classes = [CanViewOperationalReports]

    def get(self, request):
        # 1. Approval Counts
        pending_pos = PurchaseOrder.objects.filter(is_deleted=False, status='pending').count()
        pending_reqs = Requisition.objects.filter(
            is_deleted=False, status__in=_AWAITING_REVIEW,
        ).count()
        pending_leaves = Leave.objects.filter(is_deleted=False, status='pending').count()
        pending_payments = Payment.objects.filter(is_deleted=False, confirmed_at__isnull=True).count()

        # 2. Daily Revenue (Last 7 days)
        today = timezone.now().date()
        daily_revenue = []
        for i in range(6, -1, -1):
            day = today - timedelta(days=i)
            total = Payment.objects.filter(
                is_deleted=False,
                confirmed_at__date=day
            ).aggregate(total=Sum('amount'))['total'] or 0
            daily_revenue.append({
                "date": day.strftime("%a"),
                "revenue": float(total)
            })

        return Response({
            "approvals": {
                "purchase_orders": pending_pos,
                "requisitions": pending_reqs,
                "leave_requests": pending_leaves,
                "pending_payments": pending_payments,
            },
            "daily_revenue": daily_revenue
        })


class DashboardAnalyticsView(APIView):
    """
    Advanced analytics for Director, Finance, HR, Programs Director, and Production Manager Dashboards:
    - Daily revenue chart
    - Daily clients chart
    - Daily expenses chart
    - Program approvals chart
    - Presenter activity chart
    - Production queue stats
    - Detailed pending approvals (with comments)
    """
    # Station-wide numbers: management only. Role dashboards use
    # /reports/dashboard/, which is cut to each user's capabilities.
    permission_classes = [CanViewOperationalReports]

    def get(self, request):
        try:
            # 1. Get the time range from query params (default to 7 days)
            # The frontend sends ?days=; older callers send ?period=.
            period = int(request.query_params.get('days') or request.query_params.get('period') or 7)
            period = max(1, min(period, 366))
            start_date = timezone.now().date() - timedelta(days=period)

            # 2. Daily Revenue (Confirmed Payments)
            revenue_data = []
            for i in range(period - 1, -1, -1):
                day = timezone.now().date() - timedelta(days=i)
                total = Payment.objects.filter(
                    is_deleted=False, 
                    confirmed_at__date=day
                ).aggregate(total=Sum('amount'))['total'] or 0
                revenue_data.append({"date": day.strftime("%a %d"), "revenue": float(total)})

            # 3. Daily Clients (New registrations)
            client_data = []
            for i in range(period - 1, -1, -1):
                day = timezone.now().date() - timedelta(days=i)
                count = Client.objects.filter(
                    is_deleted=False,
                    created_at__date=day
                ).count()
                client_data.append({"date": day.strftime("%a %d"), "clients": count})

            # 4. Daily Expenses (For Finance Dashboard)
            expense_data = []
            for i in range(period - 1, -1, -1):
                day = timezone.now().date() - timedelta(days=i)
                total = Expense.objects.filter(
                    is_deleted=False,
                    incurred_on=day
                ).aggregate(total=Sum('amount'))['total'] or 0
                expense_data.append({"date": day.strftime("%a %d"), "expense": float(total)})

            # 5. Pending Approvals (With comments)
            pending_pos = PurchaseOrder.objects.filter(is_deleted=False, status='pending')
            pending_reqs = Requisition.objects.filter(
                is_deleted=False, status__in=_AWAITING_REVIEW,
            ).select_related("requester")
            pending_leaves = Leave.objects.filter(is_deleted=False, status='pending')

            approvals = {
                "purchase_orders": [
                    {
                        "id": po.id, 
                        "title": f"{po.po_number or 'PO'} - {po.client.display_name}", 
                        "amount": float(po.amount), 
                        "comment": po.accountant_notes
                    } 
                    for po in pending_pos
                ],
                "requisitions": [
                    {
                        "id": req.id, 
                        "title": f"{req.requisition_number} - {req.requester.get_full_name() if req.requester else 'Unknown'}", 
                        "amount": float(req.amount_requested), 
                        "comment": req.get_status_display()
                    } 
                    for req in pending_reqs
                ],
                "leaves": [
                    {
                        "id": lv.id, 
                        "title": f"{lv.user.get_full_name()} - {lv.get_leave_type_display()}", 
                        "comment": "Awaiting approval"
                    } 
                    for lv in pending_leaves
                ]
            }

            # 6. Program Approvals (For Programs Director)
            program_status = Program.objects.filter(is_deleted=False).values('approval_status').annotate(count=Count('id'))
            program_chart = [{"status": item['approval_status'], "count": item['count']} for item in program_status]

            # 7. Presenter Activity (For Programs Director)
            presenter_data = PresenterAssignment.objects.filter(is_deleted=False).values(
                'presenter__first_name', 'presenter__last_name'
            ).annotate(count=Count('id')).order_by('-count')[:5]
            presenter_chart = [
                {"name": f"{p['presenter__first_name']} {p['presenter__last_name']}", "programs": p['count']} 
                for p in presenter_data
            ]

            # 8. Production Queue Stats (For Production Manager)
            ready_to_schedule = Enrollment.objects.filter(
                is_deleted=False, 
                status='paid'
            ).count()
            
            upcoming_slots = AirtimeSlot.objects.filter(
                is_deleted=False,
                scheduled_start__gte=timezone.now()
            ).count()

            return Response({
                "revenue_chart": revenue_data,
                "clients_chart": client_data,
                "expense_chart": expense_data,
                "approvals": approvals,
                "program_chart": program_chart,
                "presenter_chart": presenter_chart,
                "ready_to_schedule": ready_to_schedule,
                "upcoming_slots": upcoming_slots,
            })
        except ValueError:
            return Response({"error": "days must be a whole number."}, status=400)