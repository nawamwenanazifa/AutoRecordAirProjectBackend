"""requisitions/api/serializers/document_serializers.py"""
from rest_framework import serializers

from requisitions.models import RequisitionDocument


class RequisitionDocumentSerializer(serializers.ModelSerializer):
    uploaded_by_name = serializers.CharField(
        source="uploaded_by.get_full_name", read_only=True,
    )
    file_url = serializers.SerializerMethodField()

    class Meta:
        model = RequisitionDocument
        fields = [
            "id", "file", "file_url", "original_filename",
            "description",
            "uploaded_by", "uploaded_by_name",
            "created_at",
        ]
        read_only_fields = [
            "id", "file_url", "uploaded_by", "created_at",
        ]

    def get_file_url(self, obj):
        if not obj.file:
            return None
        request = self.context.get("request")
        url = obj.file.url
        return request.build_absolute_uri(url) if request else url


class RequisitionDocumentUploadSerializer(serializers.Serializer):
    """Input for attach_document service."""
    file = serializers.FileField()
    description = serializers.CharField(required=False, allow_blank=True)