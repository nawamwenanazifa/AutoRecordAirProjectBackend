"""core/access/capabilities.py
==============================

Every action the API gates, in one list. Each entry has:

    code          stable id used by views, the frontend and overrides
    module        heading it is grouped under in Settings
    label         what an administrator sees
    default_roles roles that have it unless Settings says otherwise

Views gate with ``Capability("<code>")`` (core.permissions). The
Settings page reads this list from ``/api/v1/permissions/catalog/`` and
saves per-role and per-user overrides; the resolver applies them. So the
toggles in Settings change exactly what the API enforces.

Superusers always pass. The defaults below are the spec's RBAC table (§4)
and the requisition chain (Finance → Station Manager → Director →
Accountant).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from core.constants.roles.role_groups import (
    AUDIT_VIEWERS,
    CLIENT_DESK,
    CLIENT_STATUS_AUTHORITIES,
    CLIENT_VIEWERS,
    EXECUTIVE,
    FINANCE_AUTHORIZERS,
    FINANCE_DESK,
    FINANCE_VIEWERS,
    MANAGEMENT,
    OPERATIONAL_REPORT_VIEWERS,
    PROGRAM_AUTHORITIES,
    REQUISITION_DIRECTOR_AUTHORIZERS,
    REQUISITION_FINANCE_REVIEWERS,
    REQUISITION_PAYMENT_EXECUTORS,
    REQUISITION_SM_APPROVERS,
    SYSTEM_ADMINS,
)
from core.constants.roles.roles import (
    ACCOUNTANT,
    ADMIN,
    ALL_ROLES,
    CLIENT,
    DIRECTOR,
    FINANCE,
    FINANCE_MANAGER,
    HR_OFFICER,
    PRESENTER,
    PRODUCER,
    PRODUCTION_MANAGER,
    PROGRAMS_DIRECTOR,
    RECEPTION,
    SALES_MANAGER,
    STATION_MANAGER,
)


@dataclass(frozen=True)
class CapabilityDef:
    code: str
    module: str
    label: str
    default_roles: frozenset = field(default_factory=frozenset)
    description: str = ""

    def as_dict(self):
        return {
            "code": self.code,
            "module": self.module,
            "label": self.label,
            "description": self.description,
            "default_roles": sorted(self.default_roles),
        }


def _c(code, module, label, roles, description=""):
    flat = set()
    for r in roles if isinstance(roles, (list, tuple)) else [roles]:
        flat |= set(r) if isinstance(r, (set, frozenset)) else {r}
    return CapabilityDef(code, module, label, frozenset(flat), description)


HR_DESK = frozenset({HR_OFFICER}) | EXECUTIVE

CAPABILITIES: tuple[CapabilityDef, ...] = (
    # --- Requisitions (requisition spec §2, §5) ----------------------------
    _c("requisition.view_all", "Requisitions", "See every requisition (others see only their own)",
       [FINANCE_MANAGER, FINANCE, ACCOUNTANT, STATION_MANAGER, DIRECTOR, ADMIN, HR_OFFICER]),
    _c("requisition.review", "Requisitions", "Finance review: check, forward to Station Manager or Director, close",
       REQUISITION_FINANCE_REVIEWERS),
    _c("requisition.approve", "Requisitions", "Station Manager approval or decline", REQUISITION_SM_APPROVERS),
    _c("requisition.authorize_payment", "Requisitions", "Director authorisation of payment",
       REQUISITION_DIRECTOR_AUTHORIZERS),
    _c("requisition.extra_approve", "Requisitions", "Extra approval of large requisitions",
       [FINANCE_MANAGER, ADMIN], "Needed at or above the amount set on the Requisitions page."),
    _c("requisition.manage_rules", "Requisitions", "Set the amount from which a requisition needs an extra approval",
       SYSTEM_ADMINS),
    _c("requisition.execute_payment", "Requisitions", "Accountant pays an authorised requisition",
       REQUISITION_PAYMENT_EXECUTORS),

    # --- Finance (§2.C, §2.E) ----------------------------------------------
    _c("finance.view", "Finance", "View payments, expenses, budgets and the cashbook", FINANCE_VIEWERS),
    _c("finance.record", "Finance", "Record expenses, purchase orders, refunds and petty cash", FINANCE_DESK),
    # The Director can confirm too, so a station with a single accountant is
    # never stuck when that accountant issued the invoice (maker-checker).
    _c("finance.confirm_payment", "Finance", "Confirm or reject a recorded payment", [FINANCE_DESK, DIRECTOR],
       "Nobody can confirm a payment they recorded themselves, or one against an invoice they issued."),
    _c("finance.authorize", "Finance", "Approve budgets, purchase orders and journal entries", FINANCE_AUTHORIZERS),
    _c("finance.view_reports", "Finance", "View finance statements (income statement, summary)", FINANCE_VIEWERS),
    _c("finance.view_invoices", "Finance", "View invoices, receipts and client ledgers",
       [FINANCE_VIEWERS, CLIENT_DESK]),
    # Invoicing belongs to the accountant's desk; the front desk only takes cash.
    _c("finance.issue_invoice", "Finance", "Issue invoices", [FINANCE_DESK, DIRECTOR, ADMIN]),
    _c("finance.record_cash_payment", "Finance", "Receive a cash payment from a client",
       [RECEPTION, FINANCE_DESK, EXECUTIVE]),
    _c("finance.record_payment", "Finance", "Record bank, mobile money and cheque payments",
       [FINANCE_DESK, EXECUTIVE]),
    _c("finance.cash_handover", "Finance", "See the day's collections and hand over cash at the end of a shift",
       [RECEPTION, FINANCE_DESK, EXECUTIVE],
       "Someone else on the finance desk receives the handover (finance.confirm_payment)."),
    _c("finance.create_purchase_order", "Finance", "Raise and edit client purchase orders", CLIENT_DESK),
    _c("finance.approve_refund", "Finance", "Approve a refund", [STATION_MANAGER, FINANCE_MANAGER]),
    _c("finance.authorize_refund", "Finance", "Authorise a refund", DIRECTOR),
    _c("finance.process_refund", "Finance", "Pay out an authorised refund", [ACCOUNTANT, FINANCE, FINANCE_MANAGER]),
    _c("finance.send_client_messages", "Finance", "Send a payment or invoice SMS and email to a client again",
       [RECEPTION, FINANCE_DESK, EXECUTIVE],
       "Clients are messaged automatically the moment a payment is recorded or confirmed and an invoice is issued."),

    # --- Programs and airtime (§2.B, §2.E) ---------------------------------
    _c("program.view_all", "Programs", "See every program and its price",
       ALL_ROLES - {CLIENT, PRESENTER, PRODUCER}, "Presenters and producers see only the programs they present or produce."),
    _c("program.create", "Programs", "Create programs and categories", PROGRAM_AUTHORITIES),
    _c("program.update", "Programs", "Edit programs", PROGRAM_AUTHORITIES),
    _c("program.approve", "Programs", "Approve or reject a program", PROGRAM_AUTHORITIES),
    _c("program.delete", "Programs", "Delete a program", EXECUTIVE),
    _c("airtime.view_all", "Programs", "See every airtime slot (presenters see their own)",
       [PROGRAMS_DIRECTOR, STATION_MANAGER, DIRECTOR, ADMIN]),
    _c("airtime.schedule", "Programs", "Schedule airtime slots", [PROGRAM_AUTHORITIES, PRODUCTION_MANAGER]),
    _c("airtime.clear", "Programs", "Clear a paid, approved slot to air", PROGRAM_AUTHORITIES),
    _c("airtime.log_completion", "Programs", "Log that a slot aired", [PROGRAM_AUTHORITIES, PRESENTER, PRODUCER],
       "Presenters and producers can only log their own slots."),
    _c("showlog.view", "Programs", "See customer show logs (every show aired for a client)", CLIENT_VIEWERS),
    _c("showlog.confirm", "Programs", "Record a customer's confirmation or dispute of an aired show",
       [CLIENT_DESK, PROGRAM_AUTHORITIES]),

    # --- Clients (§2.A) ----------------------------------------------------
    _c("client.view", "Clients", "View clients and contacts", CLIENT_VIEWERS),
    _c("client.manage", "Clients", "Register and edit clients and contacts", CLIENT_DESK),
    _c("client.change_status", "Clients", "Suspend, blacklist or reactivate a client", CLIENT_STATUS_AUTHORITIES),
    _c("client.manage_login", "Clients", "Give a client a login to see their own payments, or take it away",
       SYSTEM_ADMINS),
    _c("client.delete", "Clients", "Delete a client", EXECUTIVE),

    # --- Products and orders -------------------------------------------------
    _c("product.manage", "Products & orders", "Create and edit products", [EXECUTIVE, SALES_MANAGER, FINANCE_MANAGER]),
    _c("enrollment.view", "Products & orders", "View client orders", CLIENT_VIEWERS),
    _c("enrollment.create", "Products & orders", "Take a client order", CLIENT_DESK),
    _c("enrollment.update", "Products & orders", "Process an order and release it for scheduling",
       [CLIENT_DESK, PROGRAM_AUTHORITIES, PRODUCTION_MANAGER]),
    _c("enrollment.confirm", "Products & orders", "Confirm an order (accountant check)",
       [ACCOUNTANT, FINANCE, DIRECTOR, ADMIN], "Nobody can confirm an order they took themselves."),
    _c("enrollment.delete", "Products & orders", "Delete an order", EXECUTIVE),

    # --- Reports and logs (§2.C, §5) ----------------------------------------
    _c("reports.analytics", "Reports & logs", "Reports and analytics: airtime, presenters, departments, revenue trends",
       [FINANCE_VIEWERS, PROGRAMS_DIRECTOR]),
    _c("reports.financial", "Reports & logs", "Financial reports", FINANCE_VIEWERS),
    _c("reports.receivables", "Reports & logs", "Receivables report: what clients owe, aged", FINANCE_VIEWERS),
    _c("reports.payables", "Reports & logs", "Payables report: what the station owes, aged", FINANCE_VIEWERS),
    _c("reports.operational", "Reports & logs", "Operational reports", OPERATIONAL_REPORT_VIEWERS),
    _c("logs.audit", "Reports & logs", "Audit trail", AUDIT_VIEWERS),
    _c("logs.staff_activity", "Reports & logs", "Staff activity log", AUDIT_VIEWERS),
    _c("logs.broadcast", "Reports & logs", "Jazlah Soho broadcast logs", MANAGEMENT),

    # --- HR (§2.D) -----------------------------------------------------------
    _c("hr.view_staff", "HR", "View staff records", HR_DESK),
    _c("hr.register_staff", "HR", "Register staff", HR_DESK),
    _c("hr.update_staff", "HR", "Update staff records", HR_DESK),
    _c("hr.view_activity_logs", "HR", "View staff activity", [HR_DESK, FINANCE_MANAGER]),
    _c("hr.record_attendance", "HR", "Record or correct attendance for any staff member", HR_DESK),
    _c("hr.view_attendance", "HR", "See everyone's attendance and the daily clock-in board", HR_DESK,
       "Everyone can clock in and out and see their own attendance."),
    _c("hr.approve_leave", "HR", "Approve or reject leave", HR_DESK),
    _c("hr.create_performance_review", "HR", "Create performance reviews", HR_DESK),
    _c("hr.manage_salary", "HR", "Create or change salary structures", [HR_OFFICER, DIRECTOR, ADMIN]),
    _c("hr.view_salary", "HR", "View salary data", [HR_OFFICER, DIRECTOR, ADMIN, FINANCE_MANAGER]),
    _c("hr.pay_salaries", "HR", "Pay salaries and allowances", [HR_OFFICER, DIRECTOR, ADMIN, ACCOUNTANT],
       "Each payment is booked as a Salaries expense in Finance. Nobody can be paid twice for one month."),
    _c("hr.manage_settings", "HR", "Edit employee types, NSSF, PAYE bands and official leave days",
       [HR_OFFICER, DIRECTOR, ADMIN]),

    # --- Staff accounts and system settings -----------------------------------
    _c("staff.grant_access", "System",
       "Give an employee system access (username, password, role) or take it away",
       [DIRECTOR, ADMIN],
       "Employees are registered without a login. Cannot be taken away from the Director or Admin role."),
    _c("staff.manage", "System", "Register and edit employees",
       [STATION_MANAGER, DIRECTOR, ADMIN]),
    _c("staff.activate", "System", "Activate or deactivate user accounts", [DIRECTOR, ADMIN],
       "A deactivated user cannot sign in and is signed out everywhere. "
       "Cannot be taken away from the Director or Admin role."),
    _c("staff.view_presenters", "System", "See the presenter and producer lists",
       [DIRECTOR, STATION_MANAGER, PRESENTER, PROGRAMS_DIRECTOR]),
    _c("system.manage_departments", "System", "Edit departments, branches and companies", SYSTEM_ADMINS),
    _c("system.manage_permissions", "System", "Change access rights in Settings", SYSTEM_ADMINS,
       "Cannot be taken away from the Director or Admin role, so nobody is locked out."),
    _c("system.view_outbox", "System", "See every email and SMS the system sent, and send one again",
       [SYSTEM_ADMINS, FINANCE_MANAGER]),
)

CAPABILITY_CODES = frozenset(c.code for c in CAPABILITIES)
_BY_CODE = {c.code: c for c in CAPABILITIES}

# Role-level revokes the API refuses, so Settings can never lock everyone out.
LOCKED_ROLE_GRANTS = {
    "system.manage_permissions": frozenset({DIRECTOR, ADMIN}),
    "staff.activate": frozenset({DIRECTOR, ADMIN}),
    "staff.grant_access": frozenset({DIRECTOR, ADMIN}),
}

assert len(_BY_CODE) == len(CAPABILITIES), "duplicate capability code"


def get_capability(code):
    """The CapabilityDef for ``code``, or None."""
    return _BY_CODE.get(code)
