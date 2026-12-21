"""core/validators/contacts.py — only real email addresses and phone numbers.

Phone numbers
    Parsed with Google's libphonenumber (the ``phonenumbers`` package), the
    same rules Android uses. A local number such as ``0772 123456`` is read
    as Ugandan (``PHONE_DEFAULT_REGION``, "UG"); a number with ``+`` and a
    country code is read as that country's. The number must be a real,
    allocated number for its country, not just the right number of digits:
    ``0772 12345`` (too short) and ``0612 345678`` (no such prefix) are
    refused. Stored numbers are normalised to ``+256772123456``.

Email addresses
    The address must be well formed, must not belong to a throwaway
    (disposable) mail service, and its domain must exist and accept mail
    (a DNS MX record, or an A/AAAA record as RFC 5321 allows). If the DNS
    lookup itself cannot be done (no network, timeout), the address is
    accepted rather than blocking work, and the failure is logged.
    ``EMAIL_DOMAIN_CHECK=False`` turns the DNS step off.
"""
from __future__ import annotations

import logging

import phonenumbers
from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.validators import validate_email as django_validate_email
from django.utils.deconstruct import deconstructible

logger = logging.getLogger("core")

PHONE_MESSAGE = "Enter a real phone number, e.g. 0772 123456 or +256 772 123456."
PHONE_MOBILE_MESSAGE = "Enter a mobile number that can receive SMS, e.g. 0772 123456."
EMAIL_MESSAGE = "Enter a real email address, e.g. name@company.com."

# Well-known throwaway inbox services. Extend with DISPOSABLE_EMAIL_DOMAINS.
_DISPOSABLE = {
    "mailinator.com", "guerrillamail.com", "guerrillamail.net", "sharklasers.com",
    "10minutemail.com", "10minutemail.net", "tempmail.com", "temp-mail.org",
    "throwawaymail.com", "yopmail.com", "yopmail.net", "trashmail.com",
    "getnada.com", "dispostable.com", "maildrop.cc", "fakeinbox.com",
    "mailnesia.com", "mintemail.com", "mohmal.com", "emailondeck.com",
    "spamgourmet.com", "tempail.com", "tempr.email", "discard.email",
    "mailcatch.com", "moakt.com", "burnermail.io", "inboxkitten.com",
}
# Domains reserved for documentation and testing (RFC 2606 / 6761).
_RESERVED_SUFFIXES = (".test", ".example", ".invalid", ".localhost", ".local")
_RESERVED = {"example.com", "example.net", "example.org", "localhost"}

_MOBILE_TYPES = {
    phonenumbers.PhoneNumberType.MOBILE,
    phonenumbers.PhoneNumberType.FIXED_LINE_OR_MOBILE,
}


# =============================================================================
# PHONE NUMBERS
# =============================================================================

def _region():
    return str(getattr(settings, "PHONE_DEFAULT_REGION", "UG") or "UG").upper()


def parse_phone(raw):
    """Return a valid ``phonenumbers.PhoneNumber`` or ``None``."""
    if raw is None:
        return None
    raw = str(raw).strip()
    if not raw:
        return None
    if raw.startswith("00"):
        raw = "+" + raw[2:]
    try:
        number = phonenumbers.parse(raw, _region())
    except phonenumbers.NumberParseException:
        return None
    if not phonenumbers.is_valid_number(number):
        return None
    return number


def normalize_phone(raw):
    """``0772 123456`` -> ``+256772123456``; "" when not a real number."""
    number = parse_phone(raw)
    if number is None:
        return ""
    return phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.E164)


def is_mobile(raw):
    """True if the number can receive SMS (a mobile line)."""
    number = parse_phone(raw)
    return number is not None and phonenumbers.number_type(number) in _MOBILE_TYPES


@deconstructible
class PhoneNumberValidator:
    """Refuse anything that is not a real phone number.

    ``mobile_only=True`` also refuses landlines, for numbers that must
    receive SMS.
    """

    def __init__(self, mobile_only=False):
        self.mobile_only = mobile_only

    def __call__(self, value):
        if value in (None, ""):
            return
        if parse_phone(value) is None:
            raise ValidationError(PHONE_MESSAGE, code="invalid_phone")
        if self.mobile_only and not is_mobile(value):
            raise ValidationError(PHONE_MOBILE_MESSAGE, code="not_mobile")

    def __eq__(self, other):
        return isinstance(other, PhoneNumberValidator) and other.mobile_only == self.mobile_only


validate_phone_number = PhoneNumberValidator()
validate_mobile_number = PhoneNumberValidator(mobile_only=True)


# =============================================================================
# EMAIL ADDRESSES
# =============================================================================

def normalize_email(raw):
    """Trim, and lower-case the domain (the part after @)."""
    if not raw:
        return raw
    raw = str(raw).strip()
    local, sep, domain = raw.rpartition("@")
    return f"{local}{sep}{domain.lower()}" if sep else raw


def _disposable_domains():
    extra = getattr(settings, "DISPOSABLE_EMAIL_DOMAINS", None) or []
    return _DISPOSABLE | {d.strip().lower() for d in extra if d.strip()}


def _resolve(domain):
    """True / False if the domain does / does not accept mail; None if unknown."""
    import dns.exception
    import dns.resolver

    resolver = dns.resolver.Resolver()
    resolver.lifetime = float(getattr(settings, "EMAIL_DOMAIN_CHECK_TIMEOUT", 4))
    unknown = False
    for rdtype in ("MX", "A", "AAAA"):
        try:
            answer = resolver.resolve(domain, rdtype)
        except dns.resolver.NXDOMAIN:
            return False  # the domain does not exist at all
        except dns.resolver.NoAnswer:
            continue
        except (dns.resolver.NoNameservers, dns.exception.Timeout, OSError):
            unknown = True
            continue
        except dns.exception.DNSException:
            unknown = True
            continue
        if rdtype == "MX":
            # A "null MX" (RFC 7505: priority 0, target ".") says: no mail here.
            hosts = [str(r.exchange).rstrip(".") for r in answer]
            if hosts and all(h == "" for h in hosts):
                return False
        return True
    return None if unknown else False


def email_domain_accepts_mail(domain):
    """Cached DNS check. True / False, or None when DNS could not answer."""
    domain = domain.lower().rstrip(".")
    key = f"email-domain:{domain}"
    cached = cache.get(key)
    if cached is not None:
        return cached
    try:
        result = _resolve(domain)
    except Exception:  # noqa: BLE001 — a resolver bug must not block saving
        logger.exception("Email domain lookup for %s failed", domain)
        result = None
    if result is None:
        logger.warning("Could not check email domain %s (DNS unavailable); accepted.", domain)
    else:
        cache.set(key, result, 60 * 60 * 24 if result else 60 * 60)
    return result


@deconstructible
class EmailAddressValidator:
    """Refuse malformed, throwaway and non-existent-domain addresses."""

    def __call__(self, value):
        if value in (None, ""):
            return
        value = normalize_email(value)
        try:
            django_validate_email(value)
        except ValidationError:
            raise ValidationError(EMAIL_MESSAGE, code="invalid_email")
        domain = value.rpartition("@")[2]
        if "." not in domain:
            raise ValidationError(EMAIL_MESSAGE, code="invalid_email")
        if domain in _RESERVED or domain.endswith(_RESERVED_SUFFIXES):
            raise ValidationError(EMAIL_MESSAGE, code="invalid_email")
        if domain in _disposable_domains():
            raise ValidationError(
                "Throwaway (disposable) email addresses are not accepted. Use a permanent address.",
                code="disposable_email",
            )
        if getattr(settings, "EMAIL_DOMAIN_CHECK", True) and email_domain_accepts_mail(domain) is False:
            raise ValidationError(
                f"The email domain \"{domain}\" does not exist or does not receive email. Check the spelling.",
                code="email_domain",
            )

    def __eq__(self, other):
        return isinstance(other, EmailAddressValidator)


validate_email_address = EmailAddressValidator()


__all__ = [
    "EmailAddressValidator",
    "PhoneNumberValidator",
    "is_mobile",
    "normalize_email",
    "normalize_phone",
    "parse_phone",
    "validate_email_address",
    "validate_mobile_number",
    "validate_phone_number",
]
