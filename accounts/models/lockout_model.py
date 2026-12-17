"""accounts/models/lockout_model.py — failed sign-in tracking.

Kept per username as typed (lower-cased), whether or not such a user
exists, so a lockout message never tells anyone which usernames are
real. The per-address rate limit cannot do this job on its own: the
whole office shares one internet address.
"""
from django.db import models


class SignInLockout(models.Model):
    username = models.CharField(max_length=150, unique=True)
    failures = models.PositiveIntegerField(default=0)
    first_failure_at = models.DateTimeField(null=True, blank=True)
    locked_until = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "sign-in lockout"

    def __str__(self):
        return f"{self.username}: {self.failures} failures"
