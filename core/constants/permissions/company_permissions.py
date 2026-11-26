"""
core/constants/permissions/company_permissions.py
=================================================

Permission codes for the Company application. Deliberately parallel to
``clients_permissions.py`` — the Company application is the "company"
view of the same underlying Client table, so it has its own codes.
Granting ``company.register`` implies the actor may register companies
via the Company facade; it does NOT imply they may register individual
clients (that is ``client.register``).
"""
from django.db import models


class CompanyPermission(models.TextChoices):
    VIEW_COMPANY = "company.view", "View company"
    CREATE_COMPANY = "company.create", "Register a new company"
    UPDATE_COMPANY = "company.update", "Update company details"
    SUSPEND_COMPANY = "company.suspend", "Suspend a company"
    BLACKLIST_COMPANY = "company.blacklist", "Blacklist a company"
    REACTIVATE_COMPANY = "company.reactivate", "Reactivate a suspended company"
    VIEW_COMPANY_REPORTS = "company.view_reports", "View company reports"


__all__ = ["CompanyPermission"]