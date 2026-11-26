"""requisitions/api/serializers/comment_serializers.py"""
from rest_framework import serializers

from requisitions.models import RequisitionComment


class RequisitionCommentSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(
        source="author.get_full_name", read_only=True,
    )

    class Meta:
        model = RequisitionComment
        fields = ["id", "author", "author_name", "body", "created_at"]
        read_only_fields = ["id", "author", "created_at"]


class RequisitionCommentCreateSerializer(serializers.Serializer):
    """Input for add_comment service."""
    body = serializers.CharField()