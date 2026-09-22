from django.contrib import admin

from clients.models import Client, ClientContact, ClientStatusChange


class ClientContactInline(admin.TabularInline):
    model = ClientContact
    extra = 0


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ("client_code", "display_name", "client_type", "status", "phone_number", "created_at")
    list_filter = ("status", "client_type")
    search_fields = ("client_code", "company_name", "first_name", "last_name", "phone_number", "email")
    readonly_fields = ("client_code", "created_at", "updated_at")
    inlines = [ClientContactInline]


@admin.register(ClientStatusChange)
class ClientStatusChangeAdmin(admin.ModelAdmin):
    list_display = ("client", "previous_status", "new_status", "changed_by", "created_at")
    readonly_fields = [f.name for f in ClientStatusChange._meta.fields]

    def has_add_permission(self, request):
        return False