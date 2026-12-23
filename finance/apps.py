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
            register_airing_limit_explainer,
            register_late_order_checker,
            register_payment_block_explainer,
            register_payment_confirmation_checker,
        )
        from finance.services.payment_gate import (
            explain_airing_limit,
            explain_payment_block,
            is_late_order_paid,
            is_payment_confirmed,
        )

        register_payment_confirmation_checker(is_payment_confirmed)
        register_late_order_checker(is_late_order_paid)
        register_payment_block_explainer(explain_payment_block)
        register_airing_limit_explainer(explain_airing_limit)

        # Requisition §8/§9: budget validation before approval, and the
        # expense ledger entry when payment is executed.
        from finance.services.requisition_ledger import (
            check_requisition_budget,
            record_requisition_expense,
        )
        from requisitions.services.requisition_workflow_service import (
            register_budget_checker,
            register_payment_recorded_hook,
        )
        register_budget_checker(check_requisition_budget)
        register_payment_recorded_hook(record_requisition_expense)