from django.contrib import admin

from sms.models import SmsMessage


@admin.register(SmsMessage)
class SmsMessageAdmin(admin.ModelAdmin):
    list_display = ("created_at", "to", "purpose", "status", "attempts", "provider")
    list_filter = ("status", "purpose", "provider")
    search_fields = ("to", "body", "entity_id", "provider_message_id")
    readonly_fields = [f.name for f in SmsMessage._meta.fields]
