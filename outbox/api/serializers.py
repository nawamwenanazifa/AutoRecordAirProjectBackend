from rest_framework import serializers

from outbox.constants import Channel
from outbox.models import OutboundMessage
from outbox.services import latest_for, sms_backend_delivers


def message_summary(msg):
    if msg is None:
        return None
    logged_only = msg.channel == Channel.SMS and msg.provider in ("console", "locmem")
    return {
        "id": str(msg.pk),
        "channel": msg.channel,
        "purpose": msg.purpose,
        "purpose_display": msg.get_purpose_display(),
        "status": msg.status,
        "status_display": "Logged only" if logged_only and msg.status == "sent" else msg.get_status_display(),
        "logged_only": logged_only,
        "to": msg.to,
        "provider": msg.provider,
        "sent_at": msg.sent_at,
        "created_at": msg.created_at,
        "error": msg.error,
        "attempts": msg.attempts,
    }


def client_messages_map(entity, entity_ids):
    """Latest SMS and email for many records in one query: {id: {...}}."""
    ids = [str(i) for i in entity_ids]
    result = {i: {"sms": None, "email": None} for i in ids}
    if not ids:
        return result
    rows = OutboundMessage.objects.filter(entity=entity, entity_id__in=ids).order_by("-created_at")
    for msg in rows:
        slot = result[msg.entity_id]
        if slot.get(msg.channel) is None:
            slot[msg.channel] = message_summary(msg)
    return result


def client_messages_for(entity, entity_id):
    """The latest SMS and email to the client about a record, for the UI."""
    return {
        "sms": message_summary(latest_for(entity, entity_id, Channel.SMS)),
        "email": message_summary(latest_for(entity, entity_id, Channel.EMAIL)),
    }


class OutboundMessageSerializer(serializers.ModelSerializer):
    channel_display = serializers.CharField(source="get_channel_display", read_only=True)
    purpose_display = serializers.CharField(source="get_purpose_display", read_only=True)
    status_display = serializers.SerializerMethodField()
    client_name = serializers.SerializerMethodField()
    recipient_name = serializers.SerializerMethodField()

    class Meta:
        model = OutboundMessage
        fields = [
            "id", "channel", "channel_display", "purpose", "purpose_display",
            "status", "status_display", "to", "subject", "body",
            "client", "client_name", "recipient_user", "recipient_name",
            "entity", "entity_id", "provider", "provider_message_id", "cost",
            "error", "attempts", "last_attempt_at", "sent_at", "created_at",
        ]
        read_only_fields = fields

    def get_status_display(self, obj):
        if obj.status == "sent" and obj.channel == Channel.SMS and obj.provider in ("console", "locmem"):
            return "Logged only"
        return obj.get_status_display()

    def get_client_name(self, obj):
        return obj.client.display_name if obj.client_id and obj.client else None

    def get_recipient_name(self, obj):
        u = obj.recipient_user
        return (u.get_full_name() or u.username) if u else None


def delivery_status():
    from django.conf import settings

    from outbox.services import email_configured
    from outbox.sms_backends import get_backend

    try:
        sms_provider = getattr(get_backend(), "name", "")
    except Exception:  # noqa: BLE001
        sms_provider = "misconfigured"
    return {
        "sms_enabled": bool(getattr(settings, "SMS_ENABLED", True)),
        "sms_provider": sms_provider,
        "sms_delivers": sms_backend_delivers(),
        "email_enabled": bool(getattr(settings, "EMAIL_ENABLED", True)),
        "email_configured": email_configured(),
    }
