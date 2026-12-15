from rest_framework import serializers
from finance.models import PettyCashFund, PettyCashTransaction

class PettyCashTransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = PettyCashTransaction
        fields = ["id", "fund", "date", "amount", "description", "is_replenishment", "receipt", "created_at"]
        read_only_fields = ["id", "created_at", "fund", "is_replenishment"]

class PettyCashFundSerializer(serializers.ModelSerializer):
    custodian_name = serializers.CharField(source="custodian.get_full_name", read_only=True)
    transactions = PettyCashTransactionSerializer(many=True, read_only=True)

    class Meta:
        model = PettyCashFund
        fields = ["id", "custodian", "custodian_name", "float_amount", "balance", "transactions"]
        read_only_fields = ["id", "balance"]