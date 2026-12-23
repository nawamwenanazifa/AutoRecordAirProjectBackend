"""Foreign money. The books are in UGX, so an amount in another currency is
converted when it is entered, at the rate the person gives, and the original
is kept beside it."""
from decimal import ROUND_HALF_UP, Decimal

from django.db import models
from rest_framework import serializers

from core.exceptions import ValidationError

BASE_CURRENCY = "UGX"
FOREIGN_FIELDS = ("original_amount", "original_currency", "exchange_rate")


class ForeignAmountMixin(models.Model):
    """What was entered, when it was not in UGX."""

    original_amount = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    original_currency = models.CharField(max_length=3, blank=True, default="")
    exchange_rate = models.DecimalField(
        max_digits=14, decimal_places=4, null=True, blank=True, help_text="UGX for one unit of the original currency.",
    )

    class Meta:
        abstract = True


def in_ugx(amount, currency, exchange_rate):
    """(amount in UGX, the original-amount fields to store with it)."""
    if currency == BASE_CURRENCY:
        return amount, {"original_amount": None, "original_currency": "", "exchange_rate": None}
    if not exchange_rate:
        raise ValidationError(message=f"Give the exchange rate: how many UGX one {currency} is worth.")
    converted = (amount * exchange_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return converted, {"original_amount": amount, "original_currency": currency, "exchange_rate": exchange_rate}


class ForeignAmountSerializer(serializers.Serializer):
    """Adds ``currency`` and ``exchange_rate`` to an input with ``amount``."""

    currency = serializers.CharField(required=False, max_length=3)
    exchange_rate = serializers.DecimalField(
        max_digits=14, decimal_places=4, required=False, allow_null=True, min_value=Decimal("0.0001"),
    )

    def validate_currency(self, value):
        return value.upper()

    def validate(self, attrs):
        attrs = super().validate(attrs)
        currency = attrs.get("currency", BASE_CURRENCY)
        if currency != BASE_CURRENCY:
            if not attrs.get("exchange_rate"):
                raise serializers.ValidationError(
                    {"exchange_rate": f"Give the exchange rate: how many UGX one {currency} is worth."}
                )
            if "amount" not in attrs:
                raise serializers.ValidationError({"amount": f"Give the amount in {currency}."})
        return attrs


def only_ugx(value):
    if value.upper() != BASE_CURRENCY:
        raise serializers.ValidationError("Enter this amount in UGX. The books are kept in UGX.")
    return BASE_CURRENCY


__all__ = ["BASE_CURRENCY", "FOREIGN_FIELDS", "ForeignAmountMixin", "ForeignAmountSerializer", "in_ugx", "only_ugx"]
