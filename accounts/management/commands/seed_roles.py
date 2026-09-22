from django.core.management.base import BaseCommand

from accounts.models import Role
from core.constants.roles.default_role_permissions import DEFAULT_ROLE_PERMISSIONS


class Command(BaseCommand):
    help = "Seeds the standard role set with default RBAC flags (idempotent)."

    def handle(self, *args, **options):
        for name, flags in DEFAULT_ROLE_PERMISSIONS.items():
            role, created = Role.objects.update_or_create(name=name, defaults=flags)
            self.stdout.write(self.style.SUCCESS(f"{'Created' if created else 'Updated'} role: {role}"))