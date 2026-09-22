from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from accounts.models import Department, Role, User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ("username", "email", "department", "role", "is_active_staff", "is_staff")
    list_filter = ("department", "role", "is_active_staff", "is_staff")
    fieldsets = UserAdmin.fieldsets + (
        ("AutoRecords Air", {"fields": ("employee_id", "phone_number", "department", "role", "is_active_staff")}),
    )


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "head", "is_active")
    search_fields = ("name", "code")


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("name", "can_view", "can_create", "can_update", "can_approve", "can_delete", "can_report")