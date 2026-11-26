"""
core/constants/departments.py
=============================

Canonical department seed data (§3 Departments Structure).

Section 3 lists seven entries, some of which are roles masquerading
as departments. This file separates them into actual operational units.

Consumed by accounts.management.commands.seed_departments.
"""
DEPARTMENTS = [
    # (code, name, description)
    ("RCP", "Reception / Front Desk / Cashier",
     "Client registration, invoicing, front-desk operations (§3.1)."),
    ("FIN", "Finance",
     "Payments, reconciliations, financial reporting (§3.2, §2.C)."),
    ("PGM", "Programs",
     "Program scheduling, airtime planning, presenter assignment (§3.3)."),
    ("PRS", "Presenters",
     "On-air talent; view assigned programs only (§3.4)."),
    ("EDT", "Editorial / News",
     "News, current affairs, editorial content (§2.B News category)."),
    ("COM", "Commercial / Sales",
     "Client acquisition, sponsorship, marketing (§3.7)."),
    ("TEC", "Technical",
     "Broadcast engineering, IT support, system administration (§3.7)."),
    ("HRD", "Human Resources",
     "Staff registration, leave, performance, HR records (§2.D)."),
    ("STM", "Station Manager's Office",
     "Full operational oversight (§3.5)."),
    ("DIR", "Director's Office",
     "Executive authority; final approvals (§3.6)."),
    ("ADM", "Administration",
     "Cross-functional administrative operations (§3.7)."),
]

__all__ = ["DEPARTMENTS"]