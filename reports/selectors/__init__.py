"""reports/selectors/__init__.py — re-exports."""
from reports.selectors.analytics_selectors import analytics  # noqa: F401
from reports.selectors.audit_selectors import (  # noqa: F401
    audit_reports,
    periodic_report,
)
from reports.selectors.financial_selectors import (  # noqa: F401
    department_cost_vs_revenue,
    monthly_revenue,
    outstanding_balances,
    payment_method_breakdown,
    top_clients_by_revenue,
    top_revenue_generating_programs,
)
from reports.selectors.ledger_selectors import (  # noqa: F401
    payables_report,
    receivables_report,
)
from reports.selectors.operational_selectors import (  # noqa: F401
    airtime_utilization,
    department_performance,
    presenter_activity,
    programs_scheduled_per_period,
)
from reports.selectors.requisition_selectors import (  # noqa: F401
    approved_vs_declined_rate,
    average_approval_time,
    director_authorized_payments,
    monthly_expenditure,
    pending_approvals,
    requisitions_by_department,
)

__all__ = [
    # Reporting & analytics
    "analytics",
    # Audit-ready reports
    "audit_reports",
    "periodic_report",
    # Financial
    "department_cost_vs_revenue",
    "monthly_revenue",
    "outstanding_balances",
    "payment_method_breakdown",
    "top_clients_by_revenue",
    "top_revenue_generating_programs",
    # Receivables and payables
    "payables_report",
    "receivables_report",
    # Operational
    "airtime_utilization",
    "department_performance",
    "presenter_activity",
    "programs_scheduled_per_period",
    # Requisitions
    "approved_vs_declined_rate",
    "average_approval_time",
    "director_authorized_payments",
    "monthly_expenditure",
    "pending_approvals",
    "requisitions_by_department",
]