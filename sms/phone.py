"""Phone numbers to international form (+<country><number>).

Clients are registered with local numbers such as ``0772 123456``; SMS
providers want ``+256772123456``. The country code comes from
``settings.SMS_DEFAULT_COUNTRY_CODE`` (256, Uganda, by default).
"""
import re

from django.conf import settings


def normalize_phone(raw):
    """Return the number as +<digits>, or "" if it cannot be used."""
    if not raw:
        return ""
    raw = str(raw).strip()
    digits = re.sub(r"\D", "", raw)
    if not digits:
        return ""
    country = str(getattr(settings, "SMS_DEFAULT_COUNTRY_CODE", "256")).lstrip("+")
    if raw.startswith("+"):
        pass
    elif digits.startswith("00"):
        digits = digits[2:]
    elif digits.startswith(country) and len(digits) > 10:
        pass
    elif digits.startswith("0"):
        digits = country + digits[1:]
    elif len(digits) == 9:
        digits = country + digits
    if not 10 <= len(digits) <= 15:
        return ""
    return "+" + digits
