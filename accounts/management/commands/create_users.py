"""
accounts/management/commands/create_users.py
============================================

Create every login in a list, administrators included, in one go.

Run:
    python manage.py create_users users.csv --check     # look for mistakes, save nothing
    python manage.py create_users users.csv
    docker compose exec -T api python manage.py create_users - < users.csv

The file is a CSV (Excel: Save As > CSV UTF-8) with a heading row. See
docs/users.example.csv.

    first_name, last_name, username, role   required
    email, phone_number, job_title          optional

``role`` is the role's name as the system shows it ("Station Manager") or
its short code (station_manager). Everyone gets a random password, shown
once when the command finishes.

A username that already exists is left exactly as it is, so the same list
can be extended and run again. If any row has a mistake, nothing is saved
and every mistake is listed.
"""
import csv
import io
import secrets
import sys

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import Role
from core.constants.roles import ALL_ROLES, ROLE_DISPLAY_NAMES
from core.services.audit import record_audit_log
from core.validators.contacts import normalize_email, normalize_phone

REQUIRED = ("first_name", "last_name", "username", "role")
OPTIONAL = ("email", "phone_number", "job_title")

_ROLE_BY_LABEL = {
    **{slug.replace("_", " "): slug for slug in ALL_ROLES},
    **{name.lower(): slug for slug, name in ROLE_DISPLAY_NAMES.items()},
}


def _password():
    # No characters that are easily misread when copied by hand (0/O, 1/l/I).
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789"
    return "-".join("".join(secrets.choice(alphabet) for _ in range(4)) for _ in range(4))


def _messages(exc):
    if hasattr(exc, "message_dict"):
        return [f"{field}: {' '.join(msgs)}" for field, msgs in exc.message_dict.items()]
    return list(exc.messages)


class Command(BaseCommand):
    help = "Create the logins listed in a CSV file. Existing usernames are left alone."

    def add_arguments(self, parser):
        parser.add_argument("file", help="CSV file, or - to read it from standard input.")
        parser.add_argument("--check", action="store_true", help="Only look for mistakes; save nothing.")

    def handle(self, *args, file, check, **options):
        rows = self._read(file)
        roles = {role.name: role for role in Role.objects.all()}
        if not roles:
            raise CommandError("Roles are not set up yet. Run: python manage.py seed_roles")

        users, existing, problems = self._prepare(rows, roles)
        if problems:
            raise CommandError("Nothing was saved. Please correct:\n  " + "\n  ".join(problems))
        for username in existing:
            self.stdout.write(f"Skipped {username}: this login already exists.")
        if check:
            self.stdout.write(self.style.SUCCESS(f"The list is fine: {len(users)} to create."))
            return

        created = self._save(users)
        if not created:
            self.stdout.write("Nobody new to create.")
            return
        self.stdout.write(self.style.SUCCESS(f"Created {len(created)} logins. These passwords are shown only once:"))
        for user, password in created:
            self.stdout.write(f"  {user.username}  {password}  ({user.role}, {user.get_full_name()})")
        self.stdout.write("Give each person their own, and ask them to change it after signing in.")

    def _read(self, file):
        try:
            if file == "-":
                text = sys.stdin.read().lstrip("\ufeff")
            else:
                with open(file, encoding="utf-8-sig", newline="") as fh:
                    text = fh.read()
        except (OSError, UnicodeDecodeError) as exc:
            raise CommandError(f"Could not read {file}: {exc}") from exc
        # Excel writes ; between columns where the comma is the decimal mark.
        heading = text.split("\n", 1)[0]
        reader = csv.DictReader(io.StringIO(text, newline=""), delimiter=";" if ";" in heading else ",")
        columns = [(name or "").strip().lower() for name in reader.fieldnames or []]
        missing = [c for c in REQUIRED if c not in columns]
        unknown = [c for c in columns if c not in REQUIRED + OPTIONAL]
        if missing or unknown:
            raise CommandError(
                "The heading row must have: " + ", ".join(REQUIRED) + " (and may have " + ", ".join(OPTIONAL) + ")."
                + (f" Missing: {', '.join(missing)}." if missing else "")
                + (f" Not known: {', '.join(c or '(blank)' for c in unknown)}." if unknown else "")
            )
        reader.fieldnames = columns
        rows = []
        for row in reader:
            if None in row:
                raise CommandError(f"Line {reader.line_num} has more columns than the heading row.")
            values = {key: (value or "").strip() for key, value in row.items()}
            if any(values.values()):
                rows.append((reader.line_num, values))
        return rows

    def _prepare(self, rows, roles):
        User = get_user_model()
        users, existing, problems = [], [], []
        usernames, emails = set(), set()
        for line, row in rows:
            def problem(text, line=line):
                problems.append(f"Line {line}: {text}")

            username = row["username"]
            if username.lower() in usernames:
                problem(f"username {username} is in the list twice.")
                continue
            usernames.add(username.lower())
            if username and User.objects.filter(username__iexact=username).exists():
                existing.append(username)
                continue

            blank = [c for c in REQUIRED if not row[c]]
            if blank:
                problem(f"{', '.join(blank)} missing.")
                continue
            role = roles.get(_ROLE_BY_LABEL.get(row["role"].lower().replace("_", " ")))
            if role is None:
                problem(f"unknown role '{row['role']}'. Use one of: {', '.join(sorted(ROLE_DISPLAY_NAMES.values()))}.")
                continue
            if username.lower().startswith("emp-"):
                problem("usernames starting with 'emp-' are reserved.")
                continue

            email = normalize_email(row.get("email")) or None
            if email:
                if email.lower() in emails or User.objects.filter(email__iexact=email).exists():
                    problem(f"email {email} already belongs to someone else.")
                    continue
                emails.add(email.lower())
            phone = row.get("phone_number", "")
            user = User(
                username=username,
                first_name=row["first_name"],
                last_name=row["last_name"],
                email=email,
                phone_number=normalize_phone(phone) or phone,
                job_title=row.get("job_title", ""),
                role=role,
                has_system_access=True,
                access_granted_at=timezone.now(),
            )
            try:
                user.full_clean(exclude=["password"])
            except ValidationError as exc:
                for text in _messages(exc):
                    problem(text)
                continue
            users.append(user)
        return users, existing, problems

    @transaction.atomic
    def _save(self, users):
        created = []
        for user in users:
            password = _password()
            user.set_password(password)
            user.save()
            record_audit_log(
                actor=None,
                action="user.access_granted",
                entity="accounts.User",
                entity_id=user.pk,
                extra={"username": user.username, "role": user.role.name, "source": "create_users"},
            )
            created.append((user, password))
        return created
