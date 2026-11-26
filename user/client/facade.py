"""
applications/client/facade.py
=============================

The public API of the Client application.

Everything the application offers is named here and re-exported from
the package root (``client``). This file exists so a
caller can read one page and understand the whole application.

What the application offers
---------------------------
Reads
    list_clients(filters)
    get_client(client_id)
    active_clients()
    clients_with_outstanding_balance()

Writes
    register_client(...)
    update_client(...)
    suspend_client(...)
    blacklist_client(...)
    reactivate_client(...)

Supporting types
    IndividualStatus, IndividualType
    ClientNotFound, ClientAlreadyInStatus, ClientNotActive
"""
# =============================================================================
# CONSTANTS
# =============================================================================
from client.constants import (  # noqa: F401
    IndividualStatus,
    IndividualType,
)

# =============================================================================
# EXCEPTIONS
# =============================================================================
from client.exceptions import (  # noqa: F401
    ClientAlreadyInStatus,
    ClientNotActive,
    ClientNotFound,
)

# =============================================================================
# SELECTORS — read side
# =============================================================================
from client.selectors import (  # noqa: F401
    active_clients,
    clients_with_outstanding_balance,
    get_client,
    list_clients,
)

# =============================================================================
# SERVICES — write side
# =============================================================================
from client.services import (  # noqa: F401
    blacklist_client,
    reactivate_client,
    register_client,
    suspend_client,
    update_client,
)


__all__ = [
    # --- Constants ---
    "IndividualStatus",
    "IndividualType",
    # --- Exceptions ---
    "ClientAlreadyInStatus",
    "ClientNotActive",
    "ClientNotFound",
    # --- Selectors (reads) ---
    "active_clients",
    "clients_with_outstanding_balance",
    "get_client",
    "list_clients",
    # --- Services (writes) ---
    "blacklist_client",
    "reactivate_client",
    "register_client",
    "suspend_client",
    "update_client",
]