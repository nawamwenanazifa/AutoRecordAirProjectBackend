"""List stored phone numbers and email addresses that are not real.

Contacts saved before the strict checks may be malformed. This finds
them so they can be corrected; ``--fix-format`` rewrites numbers that
are valid but stored in a local form (0772 123456 -> +256772123456).
It never deletes anything.

    python manage.py check_contacts
    python manage.py check_contacts --fix-format
    python manage.py check_contacts --dns      # also look up email domains
"""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand

from core.validators.contacts import normalize_phone, validate_email_address


class Command(BaseCommand):
    help = "Report (and optionally reformat) invalid stored phone numbers and emails."

    def add_arguments(self, parser):
        parser.add_argument("--fix-format", action="store_true")
        parser.add_argument("--dns", action="store_true", help="Also check that email domains exist.")

    def handle(self, *args, fix_format, dns, **options):
        from accounts.models import User
        from clients.models import Client, ClientContact

        settings.EMAIL_DOMAIN_CHECK = bool(dns)
        problems = fixed = 0
        for model, label in ((Client, "Client"), (ClientContact, "Client contact"), (User, "Staff")):
            for obj in model.objects.all().only("pk", "phone_number", "email"):
                name = str(obj)
                phone = obj.phone_number or ""
                if phone:
                    clean = normalize_phone(phone)
                    if not clean:
                        problems += 1
                        self.stdout.write(f"{label} {name}: phone {phone!r} is not a real number")
                    elif clean != phone and fix_format:
                        model.objects.filter(pk=obj.pk).update(phone_number=clean)
                        fixed += 1
                if obj.email:
                    try:
                        validate_email_address(obj.email)
                    except ValidationError as exc:
                        problems += 1
                        self.stdout.write(f"{label} {name}: email {obj.email!r}: {exc.messages[0]}")
        self.stdout.write(f"{problems} problem(s) found" + (f", {fixed} number(s) reformatted." if fix_format else "."))
