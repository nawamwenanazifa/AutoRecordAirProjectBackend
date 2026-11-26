"""programs/api/serializers/program_category_serializers.py"""
from rest_framework import serializers

from programs.models import ProgramCategory


class ProgramCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ProgramCategory
        fields = ["id", "name", "description", "is_active", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]