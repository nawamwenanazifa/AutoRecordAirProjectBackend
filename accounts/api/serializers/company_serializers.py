from rest_framework import serializers
from accounts.models import Company, Branch

class CompanySerializer(serializers.ModelSerializer):
    class Meta:
        model = Company
        fields = ["id", "name", "code", "logo", "is_active", "created_at"]
        read_only_fields = ["id", "created_at"]

class BranchSerializer(serializers.ModelSerializer):
    class Meta:
        model = Branch
        fields = ["id", "company", "name", "location", "is_active"]