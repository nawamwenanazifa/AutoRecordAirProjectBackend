"""Pending-approval counts for the dashboard bell, limited to the areas
the signed-in user may open."""
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

class DashboardApprovalsView(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        from finance.models import PurchaseOrder, PurchaseOrderStatus, Payment
        from requisitions.models import Requisition
        from requisitions.constants import RequisitionStatus
        from programs.models import Program
        from core.constants.choices import ApprovalStatus
        from hr.models import Leave
        from hr.constants import LeaveStatus
        from core.access import effective_capabilities
        role = getattr(getattr(request.user, "role", None), "name", "")
        req_status = RequisitionStatus.SENT_TO_STATION_MANAGER if role == "station_manager" else RequisitionStatus.SENT_TO_DIRECTOR
        po_status = PurchaseOrderStatus.CASH_APPROVED if role == "station_manager" else PurchaseOrderStatus.PENDING
        entries = [
          ("purchase_orders", "Purchase orders", "finance.view_invoices", PurchaseOrder.objects.filter(is_deleted=False, status=po_status), "/finance/purchase-orders"),
          ("requisitions", "Requisitions", "requisition.view_all", Requisition.objects.filter(is_deleted=False, status=req_status), "/requisitions"),
          ("programs", "Programs", "program.approve", Program.objects.filter(is_deleted=False, approval_status=ApprovalStatus.PENDING), "/programs"),
          ("payments", "Payments", "finance.confirm_payment", Payment.objects.filter(is_deleted=False, confirmed_at__isnull=True), "/finance/payments"),
          ("leave_requests", "Leave requests", "hr.approve_leave", Leave.objects.filter(is_deleted=False, status=LeaveStatus.PENDING), "/hr/leaves"),
        ]
        # Only counts for areas this user may open.
        caps = effective_capabilities(request.user)
        return Response([{"key": key, "label": label, "count": qs.count(), "route": route}
                         for key, label, cap, qs, route in entries if cap in caps])
