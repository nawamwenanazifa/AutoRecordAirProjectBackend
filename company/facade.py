"""
applications/company/facade.py
==============================

The public API of the Company application.

Everything the application offers is named here, documented here, and
re-exported from the package root (``company``). This
file exists so a caller can read one page and understand the whole
application.

Two calling conventions
-----------------------
1. Import the package::

       from company import register_company
       company = register_company(...)

2. Import the facade module explicitly::

       from company import facade
       company = facade.register_company(...)

Both resolve to the same function.

What the application offers
---------------------------
Reads
    list_companies(filters)
    get_company(company_id)
    active_companies()
    companies_with_outstanding_balance()

Writes
    register_company(...)
    update_company(...)
    suspend_company(...)
    blacklist_company(...)
    reactivate_company(...)

Supporting types
    CompanyStatus, CompanyType
    CompanyNotFound, CompanyAlreadyInStatus, CompanyNotActive
"""
# =============================================================================
# CONSTANTS
# =============================================================================
from company.constants import (  # noqa: F401
    CompanyStatus,
    CompanyType,
)

# =============================================================================
# EXCEPTIONS
# =============================================================================
from company.exceptions import (  # noqa: F401
    CompanyAlreadyInStatus,
    CompanyNotActive,
    CompanyNotFound,
)

# =============================================================================
# SELECTORS — read side
# =============================================================================
from company.selectors import (  # noqa: F401
    active_companies,
    companies_with_outstanding_balance,
    get_company,
    list_companies,
)

# =============================================================================
# SERVICES — write side
# =============================================================================
from company.services import (  # noqa: F401
    blacklist_company,
    reactivate_company,
    register_company,
    suspend_company,
    update_company,
)


__all__ = [
    # --- Constants ---
    "CompanyStatus",
    "CompanyType",
    # --- Exceptions ---
    "CompanyAlreadyInStatus",
    "CompanyNotActive",
    "CompanyNotFound",
    # --- Selectors (reads) ---
    "active_companies",
    "companies_with_outstanding_balance",
    "get_company",
    "list_companies",
    # --- Services (writes) ---
    "blacklist_company",
    "reactivate_company",
    "register_company",
    "suspend_company",
    "update_company",
]