"""Granular permission codes for the Program & Airtime module (2.B)."""
from django.db import models


class ProgramPermission(models.TextChoices):
    VIEW_PROGRAM = "programs:view_program", "View program"
    CREATE_PROGRAM = "programs:create_program", "Create program"
    UPDATE_PROGRAM = "programs:update_program", "Update program"
    DELETE_PROGRAM = "programs:delete_program", "Delete program"
    APPROVE_PROGRAM_SCHEDULING = "programs:approve_scheduling", "Approve program scheduling"


__all__ = ["ProgramPermission"]