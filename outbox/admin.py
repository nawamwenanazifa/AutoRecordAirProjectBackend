from django.contrib import admin

from outbox.models import OutboundMessage


@admin.register(OutboundMessage)
class OutboundMessageAdmin(admin.ModelAdmin):
    list_display = ("created_at", "channel", "to", "purpose", "status", "attempts", "provider")
    list_filter = ("channel", "status", "purpose", "provider")
    search_fields = ("to", "subject", "body", "entity_id", "provider_message_id")
    readonly_fields = [f.name for f in OutboundMessage._meta.fields]
