"""
applications/client/constants.py
================================

Enums specific to the Client application.

What this file does
-------------------
Re-exports the underlying ``clients.constants`` choices under
application-level names, so callers of the Client application don't
need to know the ``clients`` module exists.

Spec reference
--------------
§2.A — "Client status (Active, Suspended, Blacklisted)".
"""
from clients.constants import ClientStatus, ClientType


# =============================================================================
# APPLICATION CONSTANTS
# =============================================================================

class IndividualType:
    """An individual-client row always has client_type=INDIVIDUAL.

    Named ``IndividualType`` (not ``ClientType``) to avoid colliding
    with the underlying enum and to make the discriminator explicit —
    this application is for individuals, not companies.
    """

    CLIENT_TYPE = ClientType.INDIVIDUAL


class ClientStatus_:
    """Individual-client status, mirroring the underlying client
    status choices.

    Trailing underscore is a deliberate convention — the name
    ``ClientStatus`` is the underlying enum imported above, and we
    don't want to shadow it. Callers import this as
    ``from applications.client import IndividualStatus`` (via the
    facade) and never see the underscore.
    """

    ACTIVE = ClientStatus.ACTIVE
    SUSPENDED = ClientStatus.SUSPENDED
    BLACKLISTED = ClientStatus.BLACKLISTED

    CHOICES = ClientStatus.choices


# Re-export under a clean name for the facade
IndividualStatus = ClientStatus_


__all__ = ["IndividualStatus", "IndividualType"]