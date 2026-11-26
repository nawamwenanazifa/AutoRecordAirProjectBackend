"""
accounts/management/commands/seed_departments.py
================================================

Idempotent seed for the 11 canonical departments (§3).

Run:  python manage.py seed_departments

Safe to run repeatedly.
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import Department
from core.constants.departments import DEPARTMENTS


class Command(BaseCommand):
    help = "Seed the canonical station departments (§3)."

    @transaction.atomic
    def handle(self, *args, **options):
        created, updated = 0, 0

        for code, name, description in DEPARTMENTS:
            dept, was_created = Department.objects.get_or_create(
                code=code,
                defaults={"name": name, "is_active": True},
            )
            if was_created:
                created += 1
                self.stdout.write(self.style.SUCCESS(f"  + {code}  {name}"))
            else:
                if dept.name != name:
                    dept.name = name
                    dept.save(update_fields=["name", "updated_at"])
                    updated += 1
                    self.stdout.write(self.style.WARNING(f"  ~ {code}  {name} (renamed)"))

        self.stdout.write(self.style.SUCCESS(
            f"Departments: {created} created, {updated} updated, "
            f"{Department.objects.count()} total."
        ))