"""
accounts/management/commands/create_login.py
============================================

Create (or reset) a staff login with a role, for test and demo accounts.

Run:
    python manage.py create_login producer_one --role producer --password 'Test@12345'

Optional: --first-name, --last-name, --email. Running it again for the
same username sets the role and password again and keeps the account
able to sign in, so it is safe to repeat. The password must pass the
same rules as any other password in the system.

For a client use create_client_login: their login needs a client record.
"""
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import Role
from core.constants.roles import ALL_ROLES, CLIENT


class Command(BaseCommand):
    help = "Create or reset a staff login with a role."

    def add_arguments(self, parser):
        parser.add_argument("username")
        parser.add_argument("--role", required=True, help="Role slug, e.g. producer, reception, hr_officer.")
        parser.add_argument("--password", required=True)
        parser.add_argument("--first-name", default="")
        parser.add_argument("--last-name", default="")
        parser.add_argument("--email", default=None)

    @transaction.atomic
    def handle(self, *args, username, role, password, first_name, last_name, email, **options):
        if role == CLIENT:
            raise CommandError("A client's login belongs to a client record. Use: python manage.py create_client_login")
        if role not in ALL_ROLES:
            raise CommandError(f"Unknown role '{role}'. Choose one of: {', '.join(sorted(ALL_ROLES))}.")
        role_obj = Role.objects.filter(name=role).first()
        if role_obj is None:
            raise CommandError("Roles are not set up yet. Run: python manage.py seed_roles")

        User = get_user_model()
        user = User.objects.filter(username=username).first()
        created = user is None
        if created:
            user = User(username=username)
        if first_name or created:
            user.first_name = first_name or username.replace("_", " ").title()
        if last_name:
            user.last_name = last_name
        if email is not None:
            user.email = email or None

        try:
            validate_password(password, user=user)
        except ValidationError as exc:
            raise CommandError("Password rejected: " + " ".join(exc.messages)) from exc

        user.role = role_obj
        user.is_active = True
        user.has_system_access = True
        user.access_granted_at = user.access_granted_at or timezone.now()
        user.set_password(password)
        user.save()

        verb = "Created" if created else "Updated"
        self.stdout.write(self.style.SUCCESS(f"{verb} login '{username}' with role '{role}'."))
