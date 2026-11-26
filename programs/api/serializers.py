from rest_framework import serializers
from programs.models import Program, ProgramCategory

class ProgramCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ProgramCategory
        fields = ["id", "name", "description"]

class ProgramSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    frequency_display = serializers.CharField(source="get_frequency_display", read_only=True)

    class Meta:
        model = Program
        fields = [
            "id", "name", "category", "category_name", "frequency", 
            "frequency_display", "amount", "duration_minutes", "description",
            "approval_status", "is_active", "created_at"
        ]
        read_only_fields = ["id", "created_at"]