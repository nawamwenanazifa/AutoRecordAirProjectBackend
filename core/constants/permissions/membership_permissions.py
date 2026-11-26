"""
core/constants/permissions/membership_permissions.py
====================================================

Permission codes for the Membership application.

Membership is the layer that binds a client to airtime. Its codes
cover the full pipeline: invoice → payment → confirm → schedule →
clear → complete. These are the codes the Membership application's
facade will check when a caller invokes it.
"""
from django.db import models


class MembershipPermission(models.TextChoices):
    # --- Overview ---
    VIEW_MEMBERSHIP = "membership.view", "View a client's membership overview"

    # --- Financial pipeline ---
    CREATE_INVOICE = "membership.create_invoice", "Issue a membership invoice"
    RECORD_PAYMENT = "membership.record_payment", "Record a membership payment"
    CONFIRM_PAYMENT = "membership.confirm_payment", "Confirm a membership payment"

    # --- Airtime pipeline ---
    SCHEDULE_AIRTIME = "membership.schedule_airtime", "Schedule membership airtime"
    CLEAR_AIRTIME = "membership.clear_airtime", "Clear a membership's airtime"
    COMPLETE_AIRTIME = "membership.complete_airtime", "Log completion of an airing"


__all__ = ["MembershipPermission"]