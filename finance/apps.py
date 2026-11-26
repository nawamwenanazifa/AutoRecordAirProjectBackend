"""
finance/apps.py
===============

Finance AppConfig.

At startup, installs the payment-confirmation checker into the Programs
airtime gate. This is the moment §2.E becomes satisfiable: before this
runs, airtime scheduling refuses with PAYMENT_GATE_NOT_CONFIGURED; after,
it consults ``is_payment_confirmed`` to decide.
"""
from django.apps import AppConfig


class FinanceConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "finance"
    verbose_name = "Payment & Finance"

    def ready(self):
        # Import here, not at module top, to avoid loading apps.models
        # before the app registry is populated.
        from programs.services.airtime_slot_service import (
            register_payment_confirmation_checker,
        )
        from finance.services.payment_gate import is_payment_confirmed

        register_payment_confirmation_checker(is_payment_confirmed)