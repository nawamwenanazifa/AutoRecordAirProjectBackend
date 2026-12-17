"""accounts/models/two_factor_model.py — authenticator-app sign-in codes.

One device per user: a TOTP secret shared with an authenticator app
(Google Authenticator, Microsoft Authenticator, Authy...). It counts
only once ``confirmed_at`` is set, i.e. after the user has typed a
first code from the app. Recovery codes are one-time fallbacks for a
lost phone; only their hashes are stored.
"""
from django.conf import settings
from django.db import models


class TwoFactorDevice(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, related_name="two_factor_device", on_delete=models.CASCADE,
    )
    secret = models.CharField(max_length=64)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    # The 30-second time step of the last code accepted, so a code that
    # has been used cannot be used again.
    last_used_step = models.BigIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "two-factor device"

    def __str__(self):
        return f"2FA for user {self.user_id} ({'on' if self.confirmed_at else 'pending'})"


class TwoFactorRecoveryCode(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="two_factor_recovery_codes", on_delete=models.CASCADE,
    )
    code_hash = models.CharField(max_length=128)
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "two-factor recovery code"
