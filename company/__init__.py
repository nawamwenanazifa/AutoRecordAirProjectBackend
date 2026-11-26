"""
company
=======

Company application — the public package.

Why this file is lazy
---------------------
Django imports a package's ``__init__.py`` while it's still populating
the app registry. If this file eagerly imported ``company.facade``,
the chain would reach ``clients.models``, which calls
``apps.get_containing_app_config()`` — and that method raises
``AppRegistryNotReady`` because the registry isn't done yet.

The fix is PEP 562: declare a module-level ``__getattr__`` that loads
``company.facade`` on first attribute access. By the time a caller
does ``from company import register_company``, the app registry is
fully ready. Nothing is imported at populate-time.

Usage (identical to before)::

    from company import register_company, list_companies
    # or
    from company.facade import register_company, list_companies
"""
from typing import Any

# Names this package re-exports. Kept in __all__ so both ``from
# company import *`` and IDE autocomplete work.
__all__ = [
    # Constants
    "CompanyStatus",
    "CompanyType",
    # Exceptions
    "CompanyAlreadyInStatus",
    "CompanyNotActive",
    "CompanyNotFound",
    # Selectors
    "active_companies",
    "companies_with_outstanding_balance",
    "get_company",
    "list_companies",
    # Services
    "blacklist_company",
    "reactivate_company",
    "register_company",
    "suspend_company",
    "update_company",
]


def __getattr__(name: str) -> Any:
    """PEP 562 lazy attribute lookup.

    Called by Python only when ``name`` is not found in the module
    globals. Delegates to ``company.facade`` — which is imported on
    the first access, not at package-load time.
    """
    if name in __all__:
        from company import facade
        return getattr(facade, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__():
    """Make ``dir(company)`` include the lazy names, so IDE
    introspection and interactive help see the same public API as
    eager imports would."""
    return sorted(list(globals().keys()) + __all__)