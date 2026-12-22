"""
clients/management/commands/create_client_login.py
==================================================

Create a client and the login they follow their payments with.

A new client:
    python manage.py create_client_login amina --password "Test@12345" --name "Amina Nakato" --phone 0772123456

A company: use --company "Nile Traders" (with --name for the contact person).
A client already in the system: use --client CODE, the code on their page.

Running it again for the same username sets the password again. It never
moves a login to another client.
"""
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import User
from clients.constants import ClientType
from clients.models import Client
from clients.services.client_service import audit_client_registered
from clients.services.portal_login_service import create_portal_login, reset_portal_password
from core.constants.roles import CLIENT
from core.exceptions import BaseAppException


class Command(BaseCommand):
    help = "Create a client and their login, or a login for an existing client."

    def add_arguments(self, parser):
        parser.add_argument("username")
        parser.add_argument("--password", required=True)
        parser.add_argument("--client", default="", help="Code of a client already in the system.")
        parser.add_argument("--name", default="", help="The new client's name.")
        parser.add_argument("--company", default="", help="Company name, when the new client is a company.")
        parser.add_argument("--phone", default="", help="The new client's mobile number.")
        parser.add_argument("--email", default="")

    @transaction.atomic
    def handle(self, *args, username, password, client, name, company, phone, email, **options):
        details = {"name": name, "company": company, "phone": phone, "email": email}
        if client and any(details.values()):
            raise CommandError("Use --client for an existing client, or the new client's details, not both.")

        login = User.objects.filter(
            username__iexact=username.strip(), role__name=CLIENT,
            client__isnull=False, has_system_access=True,
        ).select_related("client").first()
        try:
            if login:
                if client and login.client.client_code.lower() != client.strip().lower():
                    raise CommandError(f"'{login.username}' already belongs to {self._describe(login.client)}.")
                reset_portal_password(client=login.client, user=login, actor=None, password=password)
                verb = "New password for"
            else:
                record = self._existing(client) if client else self._register(**details)
                login = create_portal_login(client=record, actor=None, username=username, password=password)
                verb = "Created"
        except DjangoValidationError as exc:
            raise CommandError(" ".join(exc.messages)) from exc
        except BaseAppException as exc:
            raise CommandError(exc.message) from exc

        self.stdout.write(self.style.SUCCESS(
            f"{verb} login '{login.username}' of client {self._describe(login.client)}."
        ))

    @staticmethod
    def _describe(client):
        return f"{client.display_name} ({client.client_code})"

    @staticmethod
    def _existing(code):
        client = Client.objects.filter(client_code__iexact=code.strip()).first()
        if client is None:
            raise CommandError(f"There is no client with the code '{code}'.")
        return client

    @staticmethod
    def _register(*, name, company, phone, email):
        if not (name or company) or not phone:
            raise CommandError("For a new client give --name (or --company) and --phone. "
                               "For a client already in the system give --client CODE.")
        client = Client(phone_number=phone, email=email)
        if company:
            client.client_type = ClientType.COMPANY
            client.company_name, client.contact_person = company, name
        else:
            client.first_name, _, client.last_name = name.strip().partition(" ")
        client.full_clean(exclude=["client_code"])
        client.save()
        audit_client_registered(client=client, actor=None)
        return client
