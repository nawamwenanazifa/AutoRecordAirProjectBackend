from django.db import models


class ProgramPermission(models.TextChoices):
    VIEW_PROGRAM = "program.view", "View program"
    CREATE_PROGRAM = "program.create", "Create program"
    UPDATE_PROGRAM = "program.update", "Update program"
    DELETE_PROGRAM = "program.delete", "Delete program"
    APPROVE_PROGRAM_SCHEDULING = "program.approve_scheduling", "Approve program scheduling"
    CLEAR_AIRTIME = "program.clear_airtime", "Clear airtime for broadcast"
    LOG_AIRTIME_COMPLETION = "program.log_airtime_completion", "Log airtime completion"
    VIEW_PROGRAM_REPORTS = "program.view_reports", "View program reports"