"""Journal entries and the chart of accounts."""
from decimal import Decimal

from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from finance.accounts import ACCOUNT_CHOICES, ACCOUNTS, AccountType
from finance.api.permissions import CanAuthorizeFinance, CanRecordFinance, CanViewFinance
from finance.models import JournalEntry, JournalLine
from finance.services.journal_service import decide_journal_entry, record_journal_entry


class JournalLineSerializer(serializers.ModelSerializer):
    account = serializers.ChoiceField(choices=ACCOUNT_CHOICES)
    account_display = serializers.CharField(source="get_account_display", read_only=True)
    debit = serializers.DecimalField(max_digits=16, decimal_places=2, min_value=Decimal("0"), default=Decimal("0"))
    credit = serializers.DecimalField(max_digits=16, decimal_places=2, min_value=Decimal("0"), default=Decimal("0"))

    class Meta:
        model = JournalLine
        fields = ["account", "account_display", "debit", "credit"]


class JournalEntrySerializer(serializers.ModelSerializer):
    lines = JournalLineSerializer(many=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    created_by_name = serializers.CharField(source="created_by.get_full_name", read_only=True, default="")
    decided_by_name = serializers.CharField(source="decided_by.get_full_name", read_only=True, default="")

    class Meta:
        model = JournalEntry
        fields = [
            "id", "reference_number", "date", "description", "status", "status_display",
            "created_by", "created_by_name", "decided_by_name", "decided_at", "created_at", "lines",
        ]
        read_only_fields = ["id", "reference_number", "status", "created_by", "decided_at", "created_at"]


class JournalEntryViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = JournalEntry.objects.select_related("created_by", "decided_by").prefetch_related("lines")
    serializer_class = JournalEntrySerializer
    filterset_fields = ["status"]

    def get_permissions(self):
        if self.action == "create":
            return [CanRecordFinance()]
        if self.action in {"approve", "reject"}:
            return [CanAuthorizeFinance()]
        return [CanViewFinance()]

    def create(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        entry = record_journal_entry(actor=request.user, **serializer.validated_data)
        return Response(self.get_serializer(entry).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        return Response(self.get_serializer(decide_journal_entry(entry_id=pk, approve=True, actor=request.user)).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        return Response(self.get_serializer(decide_journal_entry(entry_id=pk, approve=False, actor=request.user)).data)


class LedgerAccountsView(APIView):
    """GET /finance/ledger-accounts/ — the chart of accounts."""
    permission_classes = [CanViewFinance]

    def get(self, request):
        return Response([
            {"code": code, "name": name, "type": kind, "type_display": AccountType(kind).label}
            for code, (name, kind) in sorted(ACCOUNTS.items())
        ])
