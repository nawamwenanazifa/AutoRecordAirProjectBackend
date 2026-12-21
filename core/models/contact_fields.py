"""core/models/contact_fields.py — model fields for contact details.

``PhoneNumberField`` and ``ContactEmailField`` carry the strict checks
from core.validators.contacts, so every form and API serializer built
from a model refuses fake numbers and addresses without extra code. On
save they store the clean form: ``+256772123456`` and a lower-case
domain, so searching, de-duplicating and texting all see one format.
"""
from django.db import models

from core.validators.contacts import (
    normalize_email,
    normalize_phone,
    validate_email_address,
    validate_phone_number,
)


class PhoneNumberField(models.CharField):
    default_validators = [validate_phone_number]

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("max_length", 20)
        super().__init__(*args, **kwargs)

    def to_python(self, value):
        value = super().to_python(value)
        if value:
            return normalize_phone(value) or value  # invalid stays, the validator explains
        return value

    def pre_save(self, model_instance, add):
        value = getattr(model_instance, self.attname)
        if value:
            clean = normalize_phone(value)
            if clean and clean != value:
                setattr(model_instance, self.attname, clean)
                return clean
        return value


class ContactEmailField(models.EmailField):
    default_validators = [validate_email_address]

    def to_python(self, value):
        value = super().to_python(value)
        return normalize_email(value) if value else value

    def pre_save(self, model_instance, add):
        value = getattr(model_instance, self.attname)
        if value:
            clean = normalize_email(value)
            if clean != value:
                setattr(model_instance, self.attname, clean)
                return clean
        return value


__all__ = ["ContactEmailField", "PhoneNumberField"]
