"""
core/constants/roles/role_groups.py
===================================

Named sets of role slugs, used to gate DRF views without listing slugs
inline at every call site.

Usage in a view:
    from core.constants.roles.role_groups import APPROVERS
    from core.permissions.base import InRoleGroup

    class MyView(APIView):
        permission_classes = [InRoleGroup(APPROVERS)]

Why groups instead of inline slugs?
-----------------------------------
- Centralises the "who counts as an approver" decision. If §4 changes,
  one edit fixes every view.
- Self-documenting: ``InRoleGroup(APPROVERS)`` reads better than
  ``HasAnyRoleSlug`` with a 5-item tuple.
- Testable: each group is a pure data structure.

Groups are intentionally overlapping. A role can be in MANAGEMENT and
also in APPROVERS — they answer different questions.
"""
from core.constants.roles.roles import (
    ACCOUNTANT,
    ADMIN,
    BROADCAST_ENGINEER,
    DIRECTOR,
    FINANCE,
    FINANCE_MANAGER,
    HR_OFFICER,
    MARKETING_OFFICER,
    NEWS_EDITOR,
    PRESENTER,
    PRODUCER,
    PRODUCTION_MANAGER,
    PROGRAMS_DIRECTOR,
    RECEPTION,
    REPORTER,
    SALES_MANAGER,
    STATION_MANAGER,
)


# =============================================================================
# AUTHORITY TIERS
# -----------------------------------------------------------------------------
# Broad vertical bands. Used for dashboard-level visibility and simple
# "who is above whom" checks.
# =============================================================================

# --- Executive ---------------------------------------------------------------
# Top-level governance. See everything, decide everything.
EXECUTIVE = frozenset({DIRECTOR, STATION_MANAGER, ADMIN})


# --- Management --------------------------------------------------------------
# Department heads plus executive. Used for dashboard-level visibility
# across the whole station.
MANAGEMENT = frozenset({
    DIRECTOR,
    STATION_MANAGER,
    ADMIN,
    FINANCE_MANAGER,
    PROGRAMS_DIRECTOR,
    NEWS_EDITOR,
    SALES_MANAGER,
    HR_OFFICER,
})


# --- Department heads --------------------------------------------------------
# Heads only, no executive. Used when a decision belongs to a department
# head but should not bypass the executive chain.
DEPARTMENT_HEADS = frozenset({
    FINANCE_MANAGER,
    PROGRAMS_DIRECTOR,
    NEWS_EDITOR,
    SALES_MANAGER,
    HR_OFFICER,
})


# =============================================================================
# WORKFLOW-SPECIFIC GROUPS
# -----------------------------------------------------------------------------
# The business flow (§2.E + Requisition module §5/§7) relies on these.
# Each represents a step or a gate in a workflow.
# =============================================================================

# --- Finance review chain ----------------------------------------------------
# Who may review a requisition or financial document before approval.
# Includes the finance department and the executive chain (escalation can
# reach them).
FINANCIAL_REVIEWERS = frozenset({
    FINANCE_MANAGER,
    FINANCE,
    ACCOUNTANT,
    STATION_MANAGER,
    DIRECTOR,
    ADMIN,
})


# --- Approval gate -----------------------------------------------------------
# Who may approve a workflow at the approval stage (as opposed to
# reviewing it). Deliberately excludes ACCOUNTANT — accountant executes,
# never approves (segregation of duties).
APPROVERS = frozenset({DIRECTOR, STATION_MANAGER, ADMIN})


# --- Payment execution -------------------------------------------------------
# Who may execute payment once Director authorization lands (§5/§7).
# ACCOUNTANT and FINANCE are here; STATION_MANAGER and DIRECTOR are
# deliberately NOT — they authorize, they do not execute.
PAYMENT_EXECUTORS = frozenset({
    ACCOUNTANT,
    FINANCE,
    FINANCE_MANAGER,
    ADMIN,
})


# --- Program authorities -----------------------------------------------------
# Who may act on programs: create, approve scheduling, clear airtime (§2.B).
PROGRAM_AUTHORITIES = frozenset({
    PROGRAMS_DIRECTOR,
    STATION_MANAGER,
    DIRECTOR,
    ADMIN,
})


# =============================================================================
# DOMAIN GROUPS
# -----------------------------------------------------------------------------
# Convenience groups matching RoleDomain. Used for departmental reports
# and dashboards.
# =============================================================================

# --- Editorial ---------------------------------------------------------------
EDITORIAL = frozenset({NEWS_EDITOR, REPORTER, PRODUCER})


# --- Commercial --------------------------------------------------------------
# Client-facing revenue generation. Reception is here because front-desk
# staff register clients and raise invoices (§2.E step 1).
COMMERCIAL = frozenset({SALES_MANAGER, MARKETING_OFFICER, RECEPTION})


# --- Technical ---------------------------------------------------------------
TECHNICAL = frozenset({BROADCAST_ENGINEER, ADMIN})


# --- Support -----------------------------------------------------------------
SUPPORT = frozenset({HR_OFFICER, RECEPTION})


# --- Front desk --------------------------------------------------------------
# Specific operational group for the registration → invoice path.
FRONT_DESK = frozenset({RECEPTION, ADMIN})


# --- Read-only operators -----------------------------------------------------
# Roles that see assigned data but never write. Presenters see only
# programs they are assigned to — the view enforces the row filter;
# this group is for the "no write" gate.
READ_ONLY = frozenset({PRESENTER})


# --- Requisition workflow, one group per step (Requisition spec §2, §5) ------
# Kept deliberately narrow: each step belongs to the department the spec
# names, so no role can walk a requisition through two levels.
REQUISITION_FINANCE_REVIEWERS = frozenset({FINANCE, FINANCE_MANAGER})
REQUISITION_SM_APPROVERS = frozenset({STATION_MANAGER})
REQUISITION_DIRECTOR_AUTHORIZERS = frozenset({DIRECTOR})
REQUISITION_PAYMENT_EXECUTORS = frozenset({ACCOUNTANT, FINANCE_MANAGER})

# --- Finance desk ----------------------------------------------------------------
# Day-to-day finance writers (invoices, expenses, refunds, POs, petty cash).
FINANCE_DESK = frozenset({FINANCE, FINANCE_MANAGER, ACCOUNTANT})
# Who may authorize money leaving the station (refunds, POs, petty cash top-ups).
FINANCE_AUTHORIZERS = frozenset({FINANCE_MANAGER, STATION_MANAGER, DIRECTOR})
# Who may read financial reports and the money tables.
FINANCE_VIEWERS = FINANCIAL_REVIEWERS
# Who may read operational reports.
OPERATIONAL_REPORT_VIEWERS = MANAGEMENT | FINANCE_VIEWERS | {PRODUCER, PRODUCTION_MANAGER}
# Client-facing desk: register clients, book products, raise invoices (§4 Reception).
CLIENT_DESK = frozenset({RECEPTION, SALES_MANAGER, MARKETING_OFFICER}) | FINANCE_DESK | EXECUTIVE
# Who may change a client's status (suspend / blacklist / reactivate).
CLIENT_STATUS_AUTHORITIES = frozenset({STATION_MANAGER, DIRECTOR, FINANCE_MANAGER, SALES_MANAGER})
# Who may look clients up (front desk, finance, programs, management).
CLIENT_VIEWERS = CLIENT_DESK | FINANCE_VIEWERS | PROGRAM_AUTHORITIES | {PRODUCER, PRODUCTION_MANAGER}
# Who may read the audit trail (§11 audit readiness).
AUDIT_VIEWERS = EXECUTIVE | {FINANCE_MANAGER}
# System configuration (departments, branches, permission overrides).
SYSTEM_ADMINS = frozenset({ADMIN, DIRECTOR})


# =============================================================================
# PUBLIC EXPORTS
# =============================================================================

__all__ = [
    # Authority tiers
    "EXECUTIVE",
    "MANAGEMENT",
    "DEPARTMENT_HEADS",
    # Workflow groups
    "FINANCIAL_REVIEWERS",
    "APPROVERS",
    "PAYMENT_EXECUTORS",
    "PROGRAM_AUTHORITIES",
    # Domain groups
    "EDITORIAL",
    "COMMERCIAL",
    "TECHNICAL",
    "SUPPORT",
    "FRONT_DESK",
    "READ_ONLY",
    # Workflow steps / desks
    "REQUISITION_FINANCE_REVIEWERS",
    "REQUISITION_SM_APPROVERS",
    "REQUISITION_DIRECTOR_AUTHORIZERS",
    "REQUISITION_PAYMENT_EXECUTORS",
    "FINANCE_DESK",
    "FINANCE_AUTHORIZERS",
    "FINANCE_VIEWERS",
    "OPERATIONAL_REPORT_VIEWERS",
    "CLIENT_DESK",
    "CLIENT_STATUS_AUTHORITIES",
    "SYSTEM_ADMINS",
    "AUDIT_VIEWERS",
    "CLIENT_VIEWERS",
]