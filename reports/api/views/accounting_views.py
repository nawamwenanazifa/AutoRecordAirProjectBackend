"""
The books.

    GET /api/v1/reports/general-ledger/?start=&end=&account=<code>
    GET /api/v1/reports/trial-balance/?as_of=&year_start=
    GET /api/v1/reports/balance-sheet/?as_of=&year_start=

``year_start`` is the first day of the station's financial year, 1 January of
the report's year unless given.
"""
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from core.utils.periods import parse_date_param, parse_period
from finance.accounts import ACCOUNTS
from finance.api.permissions import CanViewFinanceReports
from reports.selectors.accounting_selectors import balance_sheet, general_ledger, trial_balance


def _as_of(request):
    as_of = parse_date_param(request, "as_of") or timezone.localdate()
    year_start = parse_date_param(request, "year_start")
    if year_start and year_start > as_of:
        raise ValidationError({"year_start": "Must be on or before the report date."})
    return {"as_of": as_of, "year_start": year_start}


class GeneralLedgerView(APIView):
    permission_classes = [CanViewFinanceReports]

    def get(self, request):
        start, end = parse_period(request)
        end = end or timezone.localdate()
        account = request.query_params.get("account") or None
        if account and account not in ACCOUNTS:
            raise ValidationError({"account": "No such account."})
        return Response(general_ledger(start=start or end.replace(day=1), end=end, account=account))


class TrialBalanceView(APIView):
    permission_classes = [CanViewFinanceReports]

    def get(self, request):
        return Response(trial_balance(**_as_of(request)))


class BalanceSheetView(APIView):
    permission_classes = [CanViewFinanceReports]

    def get(self, request):
        return Response(balance_sheet(**_as_of(request)))
