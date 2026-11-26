"""
client
======

Client application — the public package.

See ``company/__init__.py`` for the full rationale on the lazy import
pattern (PEP 562). The shape is identical here.

Usage::

    from client import register_client, list_clients
    # or
    from client.facade import register_client, list_clients
"""
from typing import Any

__all__ = [
    # Constants
    "IndividualStatus",
    "IndividualType",
    # Exceptions
    "ClientAlreadyInStatus",
    "ClientNotActive",
    "ClientNotFound",
    # Selectors
    "active_clients",
    "clients_with_outstanding_balance",
    "get_client",
    "list_clients",
    # Services
    "blacklist_client",
    "reactivate_client",
    "register_client",
    "suspend_client",
    "update_client",
]


def __getattr__(name: str) -> Any:
    if name in __all__:
        from client import facade
        return getattr(facade, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__():
    return sorted(list(globals().keys()) + __all__)