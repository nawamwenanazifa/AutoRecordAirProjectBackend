"""accounts/managers/user_manager.py - built from UserQuerySet so
User.objects.with_role(...) / .in_department(...) / .active_staff()
chains work, on top of Django's own UserManager behaviour (password
hashing on create_user, etc.)."""
from django.contrib.auth.models import UserManager as DjangoUserManager
from django.db import models

from accounts.querysets.user_qs import UserQuerySet


class UserManager(DjangoUserManager.from_queryset(UserQuerySet)):
    pass