"""
programs/models/airtime_slot_model.py — §2.B + §2.E.

A concrete scheduled airing: which program, which client booked it,
when it runs, who presents it, and its clearance/completion state.

Payment gate note
-----------------
§2.E requires confirmed payment before scheduling. The gate is enforced
in AirtimeSlotService against a deferred hook that Finance installs.
The model does NOT carry an FK to an Invoice — that would couple
Programs to Finance at the schema level and create a circular import.
"""
from django.conf import settings
from django.db import models
from core.files import RandomUploadPath
from core.validators.uploads import validate_document_upload

from clients.models import Client
from core.models import BaseModel
from programs.constants import (
    ClearanceStatus,
    ConfirmationChannel,
    CustomerConfirmationStatus,
)
from programs.managers.airtime_slot_manager import (
    ActiveAirtimeSlotManager,
    AllAirtimeSlotManager,
)
from programs.models.airtime_booking_model import AirtimeBooking
from programs.models.program_model import Program


class AirtimeSlot(BaseModel):
    program = models.ForeignKey(
        Program, related_name="airtime_slots",
        on_delete=models.PROTECT,
    )
    client = models.ForeignKey(
        Client, related_name="airtime_slots",
        on_delete=models.PROTECT,
    )
    # The client order this airing fulfils, so the show log can say which
    # product was aired. Optional: slots booked before this existed, or
    # booked directly, have none.
    enrollment = models.ForeignKey(
        "products.Enrollment", related_name="airtime_slots",
        null=True, blank=True, on_delete=models.SET_NULL,
    )
    # The booking this airing belongs to, and its place in it ("3 of 14").
    # Empty on slots scheduled one at a time.
    booking = models.ForeignKey(
        AirtimeBooking, related_name="slots",
        null=True, blank=True, on_delete=models.SET_NULL,
    )
    airing_number = models.PositiveIntegerField(null=True, blank=True)
    scheduled_start = models.DateTimeField(db_index=True)
    scheduled_end = models.DateTimeField(db_index=True)
    presenter = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="airtime_slots_presented",
        null=True, blank=True, on_delete=models.SET_NULL,
        help_text="Overrides the program's primary presenter if set.",
    )

    # --- NEW FIELD FOR PRESENTER PORTAL ---
    ad_copy = models.TextField(
        blank=True, 
        default="", 
        help_text="The script the presenter needs to read."
    )
    # --------------------------------------

    # §2.E 'Clearance status'
    clearance_status = models.CharField(
        max_length=10, choices=ClearanceStatus.choices,
        default=ClearanceStatus.PENDING, db_index=True,
    )
    cleared_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="airtime_slots_cleared",
        null=True, blank=True, on_delete=models.SET_NULL,
    )
    cleared_at = models.DateTimeField(null=True, blank=True)
    block_reason = models.CharField(
        max_length=255, blank=True, default="",
        help_text="Why a blocked slot was taken off air.",
    )

    # §2.E step 9 'Completion logged'
    completion_logged_at = models.DateTimeField(null=True, blank=True)
    completion_notes = models.TextField(blank=True, default="")
    
    # --- NEW FIELD FOR PROOF OF BROADCAST ---
    completion_proof = models.FileField(
        upload_to=RandomUploadPath("broadcast_proofs/%Y/%m"), validators=[validate_document_upload], null=True, blank=True,
        help_text="Proof of broadcast (image, audio, or document)."
    )
    # ----------------------------------------

    completed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="airtime_slots_completed",
        null=True, blank=True, on_delete=models.SET_NULL,
    )

    # --- Customer show log: the customer confirms the show was done -------
    customer_confirmation_status = models.CharField(
        max_length=10, choices=CustomerConfirmationStatus.choices,
        default=CustomerConfirmationStatus.PENDING, db_index=True,
    )
    customer_confirmed_at = models.DateTimeField(null=True, blank=True)
    customer_contact_name = models.CharField(
        max_length=150, blank=True, default="",
        help_text="The person at the customer who gave the confirmation.",
    )
    customer_confirmation_channel = models.CharField(
        max_length=10, choices=ConfirmationChannel.choices, blank=True, default="",
    )
    customer_confirmation_note = models.TextField(blank=True, default="")
    customer_confirmation_recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="airtime_confirmations_recorded",
        null=True, blank=True, on_delete=models.SET_NULL,
    )

    objects = ActiveAirtimeSlotManager()
    all_objects = AllAirtimeSlotManager()

    class Meta(BaseModel.Meta):
        ordering = ["scheduled_start"]
        indexes = [
            models.Index(fields=["scheduled_start", "clearance_status"]),
            models.Index(fields=["client", "scheduled_start"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(scheduled_end__gt=models.F("scheduled_start")),
                name="airtime_slot_end_after_start",
            ),
        ]

    @property
    def duration_seconds(self):
        return int((self.scheduled_end - self.scheduled_start).total_seconds())

    def __str__(self):
        return f"{self.program.name} @ {self.scheduled_start:%Y-%m-%d %H:%M}"