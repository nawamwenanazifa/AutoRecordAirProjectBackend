"""clients/constants.py - choices local to this module. Shared choices
(Frequency, used by program preferences) live in core/constants/choices.py."""
from django.db import models


class ClientType(models.TextChoices):
    INDIVIDUAL = "individual", "Individual"
    COMPANY = "company", "Company"


class ClientStatus(models.TextChoices):
    ACTIVE = "active", "Active"
    SUSPENDED = "suspended", "Suspended"
    BLACKLISTED = "blacklisted", "Blacklisted"


class ProgramCategory(models.TextChoices):
    """Spec section 2.A - clients declare an intended program category
    at registration time (News, Sports, Talk Shows, Advertisements)."""

    NEWS = "news", "News"
    SPORTS = "sports", "Sports"
    TALK_SHOW = "talk_show", "Talk Shows"
    ADVERTISEMENT = "advertisement", "Advertisements"
    OTHER = "other", "Other"