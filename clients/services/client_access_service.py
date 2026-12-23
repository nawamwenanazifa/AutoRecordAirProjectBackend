"""clients/services/client_access_service.py - a registered client creates or
resets their own password.

1. They give their registered name and phone number.
2. If those match a client, a 6-digit code is texted to that number.
3. The code and a new password give them a login, or a new password for the
   one they have.

A name and phone number are easy for others to know, so the code is what
proves who is asking. The answer to step 1 is the same whether or not the
details match, so nobody can use it to find out who the station's clients are.
"""
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac

from accounts.models import User
from accounts.services.sign_in_security import clear_sign_in_failures
from accounts.services.user_service import _validate_password
from clients.constants import ClientStatus
from clients.models import Client, ClientAccessCode
from clients.services.client_service import CLIENT_ENTITY
from clients.services.portal_login_service import create_portal_login, reset_portal_password
from core.constants.roles import CLIENT
from core.exceptions import ValidationError
from core.services.audit import record_audit_log
from core.validators.contacts import normalize_phone
from outbox.constants import Purpose
from outbox.services import send_secret_sms

CODE_MINUTES = 10
MAX_ATTEMPTS = 5       # wrong codes before a code stops working
RESEND_SECONDS = 60    # between two codes to one client
MAX_CODES_PER_DAY = 5  # to one client


def _words(name):
    return sorted((name or "").casefold().replace(",", " ").split())


def _is_named(client, name):
    """The name as registered, in any letter case and word order."""
    given = _words(name)
    known = (client.display_name, f"{client.first_name} {client.last_name}", client.company_name, client.contact_person)
    return bool(given) and any(given == _words(k) for k in known)


def _logins(client):
    return User.objects.filter(client=client, role__name=CLIENT)


def _may_have_access(client):
    """Not when deleted or blacklisted, nor when staff took the client's logins away."""
    if client.is_deleted or client.status == ClientStatus.BLACKLISTED:
        return False
    logins = _logins(client)
    return not logins.exists() or logins.filter(has_system_access=True, is_active=True).exists()


def _find_client(name, phone):
    matches = [
        c for c in Client.objects.filter(phone_number=phone).order_by("created_at")
        if _is_named(c, name) and _may_have_access(c)
    ]
    # Registered twice by mistake: the record they already sign in to.
    return next((c for c in matches if _logins(c).exists()), matches[0] if matches else None)


def _hash(code_id, code):
    return salted_hmac("clients.access_code", f"{code_id}:{code}", algorithm="sha256").hexdigest()


@transaction.atomic
def request_access_code(*, name, phone_number):
    """Text a code if the details match a client. Never says whether they do."""
    phone = normalize_phone(phone_number)
    client = _find_client(name, phone) if phone else None
    if client is None:
        return
    Client.objects.select_for_update().get(pk=client.pk)  # one request at a time per client
    now = timezone.now()
    recent = ClientAccessCode.objects.filter(client=client, created_at__gt=now - timedelta(days=1))
    if recent.count() >= MAX_CODES_PER_DAY or recent.filter(
        created_at__gt=now - timedelta(seconds=RESEND_SECONDS)
    ).exists():
        return

    recent.filter(used_at__isnull=True).update(expires_at=now)  # only the newest code works
    code = f"{secrets.randbelow(10**6):06d}"
    row = ClientAccessCode(client=client, phone_number=phone, expires_at=now + timedelta(minutes=CODE_MINUTES))
    row.code_hash = _hash(row.pk, code)
    row.save()
    station = getattr(settings, "SMS_STATION_NAME", "")
    text = "{station}: your code is {code}. It works for {minutes} minutes. Never share it, not even with our staff."
    send_secret_sms(
        phone=phone, purpose=Purpose.ACCESS_CODE, client=client,
        body=text.format(station=station, code=code, minutes=CODE_MINUTES),
        shown_body=text.format(station=station, code="******", minutes=CODE_MINUTES),
    )
    record_audit_log(
        actor=None, action="client.access_code_sent", entity=CLIENT_ENTITY, entity_id=client.pk,
        extra={"client": client.display_name, "client_code": client.client_code},
    )


def _match_code(phone, code):
    """The unused code row this code belongs to. Every try is counted, and the
    count is saved even though a wrong code ends in an error."""
    live = ClientAccessCode.objects.filter(
        phone_number=phone, used_at__isnull=True, expires_at__gt=timezone.now(), attempts__lt=MAX_ATTEMPTS,
    )
    found = None
    for row in live.select_related("client"):
        if live.filter(pk=row.pk).update(attempts=F("attempts") + 1) and constant_time_compare(
            row.code_hash, _hash(row.pk, code)
        ):
            found = row
    return found


def _login_to_set(client):
    """The login whose password is being set, or None to make one."""
    active = _logins(client).filter(has_system_access=True, is_active=True)
    own = active.filter(username=client.client_code).first()
    if own:
        return own
    # Several people at a company each have a login: leave theirs alone.
    return active.first() if active.count() == 1 else None


def set_password_with_code(*, phone_number, code, password):
    """Give the client the code was sent to this password. Returns their login."""
    _validate_password(password, User())  # before a try is used up
    phone = normalize_phone(phone_number)
    row = _match_code(phone, (code or "").strip()) if phone else None
    if row is None or row.client.phone_number != phone or not _may_have_access(row.client):
        raise ValidationError(message="That code is wrong or has expired. Check it, or ask for a new one.",
                              code="ACCESS_CODE_INVALID")
    client = row.client
    with transaction.atomic():
        if not ClientAccessCode.objects.filter(pk=row.pk, used_at__isnull=True).update(used_at=timezone.now()):
            raise ValidationError(message="That code has already been used. Ask for a new one.",
                                  code="ACCESS_CODE_INVALID")
        login = _login_to_set(client)
        if login:
            reset_portal_password(client=client, user=login, actor=None, password=password)
        else:
            login = create_portal_login(client=client, actor=None, username=client.client_code, password=password)
        clear_sign_in_failures(phone)
    return login


def usernames_for_phone(typed):
    """Usernames of the client logins behind a registered phone number. Staff
    always sign in with their username."""
    phone = normalize_phone(typed)
    if not phone:
        return []
    return list(User.objects.filter(
        role__name=CLIENT, client__phone_number=phone, client__is_deleted=False,
        has_system_access=True, is_active=True,
    ).order_by("pk").values_list("username", flat=True))
