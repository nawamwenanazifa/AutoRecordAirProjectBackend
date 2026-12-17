from rest_framework import serializers

from messaging.models import InternalMessage, MessageAttachment


class MessageAttachmentSerializer(serializers.ModelSerializer):
    file = serializers.SerializerMethodField()

    def get_file(self, obj):
        from core.files import signed_file_url

        return signed_file_url(obj.file, self.context.get("request"), filename=obj.filename)

    class Meta:
        model = MessageAttachment
        fields = ["id", "file", "filename", "created_at"]
        read_only_fields = fields


class InternalMessageSerializer(serializers.ModelSerializer):
    sender_name = serializers.CharField(source="sender.get_full_name", read_only=True)
    department_name = serializers.CharField(
        source="department.name", read_only=True, allow_null=True
    )
    attachments = MessageAttachmentSerializer(many=True, read_only=True)

    class Meta:
        model = InternalMessage
        fields = [
            "id",
            "sender",
            "sender_name",
            "department",
            "department_name",
            "recipient",
            "subject",
            "body",
            "is_read",
            "attachments",
            "created_at",
        ]
        read_only_fields = ["id", "sender", "sender_name", "department_name", "is_read", "attachments", "created_at"]
