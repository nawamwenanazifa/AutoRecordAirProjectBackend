"""
accounts/constants/permissions.py
==================================
All granular permission codes available in the system.
"""

ALL_PERMISSION_CODES = [
    # Finance
    "finance.view_invoice", "finance.create_invoice", "finance.cancel_invoice",
    "finance.view_payment", "finance.record_payment", "finance.confirm_payment",
    "finance.view_expense", "finance.record_expense",
    "finance.view_budget", "finance.create_budget",
    "finance.view_refund", "finance.create_refund", "finance.approve_refund",
    "finance.view_purchase_order", "finance.approve_purchase_order",
    "finance.view_reports", "finance.export_reports",
    # Clients
    "clients.view_client", "clients.create_client", "clients.edit_client",
    "clients.suspend_client", "clients.blacklist_client", "clients.reactivate_client",
    "clients.view_ledger",
    # Programs
    "programs.view_program", "programs.create_program", "programs.approve_program",
    "programs.view_airtime", "programs.schedule_airtime",
    "programs.assign_presenter", "programs.view_presenter",
    # HR
    "hr.view_employee", "hr.create_employee", "hr.edit_employee",
    "hr.view_leave", "hr.approve_leave", "hr.request_leave",
    "hr.view_attendance", "hr.clock_attendance",
    # Products
    "products.view_product", "products.create_product", "products.edit_product",
    "products.view_enrollment", "products.create_enrollment",
    # Admin
    "admin.view_settings", "admin.edit_settings",
    "admin.view_permissions", "admin.edit_permissions",
    "admin.view_logs", "admin.manage_users",
]