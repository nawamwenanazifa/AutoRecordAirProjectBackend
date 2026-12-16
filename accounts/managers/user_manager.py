"""accounts/managers/user_manager.py - built from UserQuerySet so
User.objects.with_role(...) / .in_department(...) / .active_staff()
chains work, on top of Django's own UserManager behaviour (password
hashing on create_user, etc.)."""
from django.contrib.auth.models import UserManager as DjangoUserManager
from django.db import models

from accounts.querysets.user_qs import UserQuerySet


class UserManager(DjangoUserManager.from_queryset(UserQuerySet)):
    def create_user(self, username, email=None, password=None, **extra_fields):
        # A user created with a password is a system user; one created
        # without (an employee record) cannot sign in until access is granted.
        extra_fields.setdefault("has_system_access", password is not None)
        return super().create_user(username, email or None, password, **extra_fields)

    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault("has_system_access", True)
        return super().create_superuser(username, email or None, password, **extra_fields)