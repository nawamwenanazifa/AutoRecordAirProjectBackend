"""
finance/api/views/invoice_views.py
==================================

Invoice endpoints. No generic POST — the `issue` action is the only
creation path, because issuing an invoice is where the reference
number is generated and the lifecycle begins.
"""
from datetime import timedelta
from decimal import Decimal

from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from clients.models import Client
from clients.services.standing import check_client_can_buy
from core.permissions import Capability
from finance.api.filters import InvoiceFilter
from finance.api.permissions import (
    CanRecordFinance,
    CanRecordInvoices,
    CanSendClientMessages,
    CanViewInvoices,
)
from finance.constants import InvoiceStatus
from finance.api.serializers import (
    InvoiceCancelSerializer,
    InvoiceCreateSerializer,
    InvoiceDetailSerializer,
    InvoiceListSerializer,
)
from finance.models import Invoice
from finance.selectors import list_invoices
from finance.services import cancel_invoice, issue_invoice
from finance.services.payment_gate import general_airtime_left
from products.models import Enrollment

REMINDER_DUE_SOON_DAYS = 3
REMINDER_LIST_SIZE = 5


def _check_covers_order(enrollment, data):
    """An order airs once its invoice is paid, so the invoice must be for
    that client and for no less than the whole order."""
    if enrollment.client_id != data["client"]:
        raise ValidationError({"client": "This order belongs to another client."})
    total = (enrollment.product.final_price * enrollment.quantity).quantize(Decimal("0.01"))
    if data["amount"] < total:
        raise ValidationError({"amount": (
            f"The order costs UGX {total:,.0f}: {enrollment.quantity} at UGX "
            f"{enrollment.product.final_price:,.0f} each. The invoice cannot be for less. "
            "The client can still pay it in parts."
        )})


class InvoiceViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Invoice.objects.all()
    filterset_class = InvoiceFilter

    def get_queryset(self):
        # Staff only. Clients read their own invoices at /portal/invoices/.
        return list_invoices(filters=self.request.query_params)

    def get_serializer_class(self):
        if self.action == "list":
            return InvoiceListSerializer
        if self.action == "issue":
            return InvoiceCreateSerializer
        if self.action == "cancel":
            return InvoiceCancelSerializer
        return InvoiceDetailSerializer

    def get_permissions(self):
        if self.action == "paid_airtime":
            return [Capability("airtime.schedule")()]
        if self.action in {"issue", "reminders"}:
            return [CanRecordInvoices()]
        if self.action == "cancel":
            return [CanRecordFinance()]
        if self.action == "send_messages":
            return [CanSendClientMessages()]
        return [CanViewInvoices()]

    @action(detail=False, methods=["post"])
    def issue(self, request):
        """POST /finance/invoices/issue/ — create a new invoice."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        enrollment_id = data.get("enrollment") or request.data.get("enrollment_id")
        enrollment = Enrollment.objects.select_related("product").filter(id=enrollment_id).first() if enrollment_id else None
        client = Client.objects.filter(pk=data["client"]).first()
        if client is not None:
            try:
                check_client_can_buy(client)
            except ValidationError as exc:
                raise ValidationError({"client": exc.detail}) from exc
        if enrollment is not None:
            _check_covers_order(enrollment, data)
        program_id = data.get("program") or (enrollment.product.program_id if enrollment and enrollment.product else None)

        # 1. Create the invoice
        invoice = issue_invoice(
            client_id=data["client"],
            category=data["category"],
            amount=data["amount"],
            currency=data.get("currency", "UGX"),
            period_start=data["period_start"],
            period_end=data["period_end"],
            due_at=data.get("due_at"),
            description=data.get("description", ""),
            actor=request.user,
            program_id=program_id,
            department_id=data["department"].pk if data.get("department") else None,
        )

        # 2. Link the invoice to the enrollment. The enrollment's status is
        # NOT changed here: confirming it is the accountant's separate
        # maker-checker step (/products/enrollments/{id}/confirm/).
        if enrollment is not None:
            enrollment.invoice = invoice
            enrollment.airings_invoiced = enrollment.quantity
            enrollment.save(update_fields=["invoice", "airings_invoiced", "updated_at"])

        return Response(
            InvoiceDetailSerializer(invoice).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        """POST /finance/invoices/{id}/cancel/ — cancel an unpaid invoice."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        invoice = cancel_invoice(
            invoice_id=pk,
            actor=request.user,
            reason=serializer.validated_data["reason"],
        )
        return Response(InvoiceDetailSerializer(invoice).data)

    @action(detail=True, methods=["post"])
    def send_messages(self, request, pk=None):
        """POST /finance/invoices/{id}/send_messages/ — SMS and email the
        client the invoice, or a reminder of what is still unpaid."""
        from core.exceptions import BusinessRuleViolation
        from outbox.client_messages import notify_invoice_issued, notify_invoice_reminder

        invoice = self.get_object()
        if invoice.status in {InvoiceStatus.CANCELLED, InvoiceStatus.PAID, InvoiceStatus.DRAFT}:
            raise BusinessRuleViolation(
                message=f"A {invoice.get_status_display().lower()} invoice is not sent to the client.",
                code="FINANCE_INVOICE_NOT_SENDABLE",
            )
        if invoice.confirmed_paid_total > 0:
            notify_invoice_reminder(invoice, actor=request.user)
        else:
            notify_invoice_issued(invoice, actor=request.user)
        return Response(InvoiceDetailSerializer(invoice).data)

    @action(detail=False, methods=["get"], url_path="paid-airtime", pagination_class=None, filterset_class=None)
    def paid_airtime(self, request):
        """GET /finance/invoices/paid-airtime/ — the clients who can be
        scheduled, each with the paid dates and programs still open.
        Shows no amounts: it is for schedulers."""
        from clients.constants import ClientStatus
        from products.models import EnrollmentStatus

        invoices = (
            Invoice.objects.fully_paid()
            .filter(period_end__gte=timezone.localdate(), client__status=ClientStatus.ACTIVE, client__is_deleted=False)
            # An order's invoice pays for that order, on the Scheduling Desk.
            .filter(enrollments__isnull=True)
            .select_related("client", "program").order_by("period_start")
        )
        clients, left = {}, {}
        for inv in invoices:
            if inv.client_id not in left:
                left[inv.client_id] = general_airtime_left(inv.client)
            money = left[inv.client_id].get(inv, 0)
            price = inv.program.amount if inv.program_id else None
            airings_left = int(money // price) if price else None
            if airings_left == 0 or (price is None and money <= 0 < inv.amount):
                continue  # Every airing it paid for is already scheduled.
            entry = clients.setdefault(inv.client_id, {
                "id": str(inv.client_id),
                "display_name": inv.client.display_name,
                "client_code": inv.client.client_code,
                "orders_waiting": 0,
                "paid": [],
            })
            entry["paid"].append({
                "reference": inv.reference_number,
                "period_start": inv.period_start,
                "period_end": inv.period_end,
                "program": str(inv.program_id) if inv.program_id else None,
                "program_name": inv.program.name if inv.program_id else None,
                # Unknown when the invoice is for any program, as prices differ.
                "airings_left": airings_left,
            })
        waiting = Enrollment.objects.filter(
            client__in=list(clients), status=EnrollmentStatus.READY_FOR_SCHEDULING,
        ).values_list("client", flat=True)
        for client_id in waiting:
            clients[client_id]["orders_waiting"] += 1
        return Response(sorted(clients.values(), key=lambda c: c["display_name"].lower()))

    @action(detail=False, methods=["get"])
    def reminders(self, request):
        """GET /finance/invoices/reminders/ — the accountant's invoicing to-do
        for the dashboard: orders with no invoice yet, invoices past due,
        invoices due within ``REMINDER_DUE_SOON_DAYS`` and drafts."""
        from products.models import EnrollmentStatus

        today = timezone.localdate()
        open_statuses = [InvoiceStatus.ISSUED, InvoiceStatus.PARTIAL, InvoiceStatus.OVERDUE]
        invoices = Invoice.objects.select_related("client")

        to_invoice = (
            Enrollment.objects.filter(is_deleted=False, invoice__isnull=True)
            .exclude(status=EnrollmentStatus.CANCELLED)
            .select_related("client", "product")
            .order_by("created_at")
        )
        overdue = invoices.filter(status__in=open_statuses, due_at__lt=today).order_by("due_at")
        due_soon = invoices.filter(
            status__in=open_statuses, due_at__gte=today,
            due_at__lte=today + timedelta(days=REMINDER_DUE_SOON_DAYS),
        ).order_by("due_at")
        drafts = invoices.filter(status=InvoiceStatus.DRAFT).order_by("created_at")

        def invoice_rows(qs):
            return [{
                "id": str(i.pk),
                "reference_number": i.reference_number,
                "client_display": i.client.display_name,
                "amount": str(i.amount),
                "currency": i.currency,
                "due_at": i.due_at,
                "outstanding_balance": str(i.outstanding_balance),
            } for i in qs[:REMINDER_LIST_SIZE]]

        orders = [{
            "id": str(e.pk),
            "client": str(e.client_id),
            "client_display": e.client.display_name if e.client else "",
            "product_display": getattr(e.product, "name", ""),
            "total_bill": e.total_bill if e.product else None,
            "booking_start": e.booking_start,
            "booking_end": e.booking_end,
            "created_at": e.created_at,
        } for e in to_invoice[:REMINDER_LIST_SIZE]]

        return Response({
            "orders_to_invoice": {"count": to_invoice.count(), "items": orders},
            "overdue": {"count": overdue.count(), "items": invoice_rows(overdue)},
            "due_soon": {"count": due_soon.count(), "items": invoice_rows(due_soon),
                         "days": REMINDER_DUE_SOON_DAYS},
            "drafts": {"count": drafts.count(), "items": invoice_rows(drafts)},
        })
