"""
applications/company/constants.py
=================================

Enums specific to the Company application.

What this file does
-------------------
Re-exports the underlying ``clients.constants`` choices under
application-level names, so callers of the Company application don't
need to know the ``clients`` module exists.

Why re-export instead of redefine
---------------------------------
The underlying ``clients`` module is the source of truth for what
statuses a client row can have. If we redefined them here, the two
would drift apart the first time a status is added. Re-exporting keeps
one source of truth and gives the application a company-shaped name
for the same value.

Spec reference
--------------
§2.A — "Client status (Active, Suspended, Blacklisted)".
"""
from clients.constants import ClientStatus, ClientType


# =============================================================================
# APPLICATION CONSTANTS
# =============================================================================

class CompanyType:
    """A company row always has client_type=COMPANY.

    Exposed as a class attribute (not a value) so callers read
    ``CompanyType.CLIENT_TYPE`` and immediately understand this is the
    discriminator that separates Company rows from Client rows in the
    underlying table.
    """

    CLIENT_TYPE = ClientType.COMPANY


class CompanyStatus:
    """Company status, mirroring the underlying client status choices.

    Values are the same strings the DB stores, so passing a value to
    a filter works without translation. The names are re-declared so
    the Company application reads naturally.
    """

    ACTIVE = ClientStatus.ACTIVE
    SUSPENDED = ClientStatus.SUSPENDED
    BLACKLISTED = ClientStatus.BLACKLISTED

    # Full Django choices tuple, for serializers and forms that need
    # the (value, label) pairs.
    CHOICES = ClientStatus.choices


__all__ = ["CompanyStatus", "CompanyType"]