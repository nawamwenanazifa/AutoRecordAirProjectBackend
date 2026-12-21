"""core/validators/fields.py — field-level validators shared by more
than one app's models."""
import re

from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator

# Kept so old migrations still import; new fields use core.validators.contacts.
phone_number_validator = RegexValidator(
    regex=re.compile(r"^\+?[0-9]{9,15}$"),
    message="Enter a valid phone number, e.g. +256700000000.",
)


def validate_positive_amount(value):
    """Used by the finance module — payments, invoices, expenses must
    always be a positive amount (spec section 2.C)."""
    if value is None or value <= 0:
        raise ValidationError("Amount must be greater than zero.")