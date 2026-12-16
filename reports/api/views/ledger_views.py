"""
reports/api/views/ledger_views.py
=================================

Receivables (aged debtors) and payables (what the station owes).

    GET /api/v1/reports/receivables/?as_of=YYYY-MM-DD&client=<uuid>
    GET /api/v1/reports/payables/?as_of=YYYY-MM-DD

Each is gated by its own capability, so Settings can grant one without
the other.
"""
import uuid

from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from reports.api.permissions import CanViewPayables, CanViewReceivables
from reports.selectors import payables_report, receivables_report


def _as_of(request):
    raw = request.query_params.get("as_of")
    if not raw:
        return timezone.localdate()
    value = parse_date(raw)
    if value is None:
        raise ValidationError({"as_of": "Use a date in the form YYYY-MM-DD."})
    return value


class ReceivablesReportView(APIView):
    permission_classes = [CanViewReceivables]

    def get(self, request):
        client_id = request.query_params.get("client") or None
        if client_id:
            try:
                uuid.UUID(client_id)
            except ValueError:
                raise ValidationError({"client": "Not a valid client id."})
        return Response(receivables_report(as_of=_as_of(request), client_id=client_id))


class PayablesReportView(APIView):
    permission_classes = [CanViewPayables]

    def get(self, request):
        return Response(payables_report(as_of=_as_of(request)))
