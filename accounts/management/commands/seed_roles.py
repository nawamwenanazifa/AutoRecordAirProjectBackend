"""
accounts/management/commands/seed_roles.py
==========================================

Idempotent seed for the 16 canonical roles.

Run:  python manage.py seed_roles

Reads DEFAULT_ROLE_PERMISSIONS (core.constants.roles) and creates or
updates a Role row per slug.

Safe to run repeatedly.
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import Role
from core.constants.roles import (
    ALL_ROLES,
    DEFAULT_ROLE_PERMISSIONS,
    ROLE_DISPLAY_NAMES,
)


class Command(BaseCommand):
    help = "Seed the canonical station roles."

    @transaction.atomic
    def handle(self, *args, **options):
        missing_flags = ALL_ROLES - DEFAULT_ROLE_PERMISSIONS.keys()
        missing_names = ALL_ROLES - ROLE_DISPLAY_NAMES.keys()
        if missing_flags:
            self.stderr.write(self.style.ERROR(
                f"Roles without default flags: {sorted(missing_flags)}"
            ))
            return
        if missing_names:
            self.stderr.write(self.style.ERROR(
                f"Roles without display names: {sorted(missing_names)}"
            ))
            return

        created, updated = 0, 0

        for slug in sorted(ALL_ROLES):
            flags = DEFAULT_ROLE_PERMISSIONS[slug]
            display = ROLE_DISPLAY_NAMES[slug]

            role, was_created = Role.objects.get_or_create(
                name=slug,
                defaults=flags,
            )

            if was_created:
                created += 1
                self.stdout.write(self.style.SUCCESS(f"  + {slug:<22} {display}"))
            else:
                dirty_fields = []
                for field, value in flags.items():
                    if getattr(role, field) != value:
                        setattr(role, field, value)
                        dirty_fields.append(field)
                if dirty_fields:
                    role.save(update_fields=dirty_fields)
                    updated += 1
                    self.stdout.write(self.style.WARNING(
                        f"  ~ {slug:<22} {display} ({', '.join(dirty_fields)})"
                    ))

        self.stdout.write(self.style.SUCCESS(
            f"Roles: {created} created, {updated} updated, "
            f"{Role.objects.count()} total."
        ))