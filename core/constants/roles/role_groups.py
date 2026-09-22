"""
core/constants/roles/role_groups.py

Named groups of roles for checks that don't map cleanly to a single
tier threshold - e.g. "either Finance or Station Manager can review
this requisition stage" (spec: Requisition Workflow Overview).
"""
from core.constants.roles.roles import ACCOUNTANT, DIRECTOR, FINANCE, PROGRAMS_DIRECTOR, STATION_MANAGER

MANAGEMENT = frozenset({STATION_MANAGER, DIRECTOR})
FINANCIAL_REVIEWERS = frozenset({FINANCE, STATION_MANAGER, DIRECTOR})
PAYMENT_EXECUTORS = frozenset({ACCOUNTANT})
APPROVERS = frozenset({PROGRAMS_DIRECTOR, STATION_MANAGER, DIRECTOR})

__all__ = ["APPROVERS", "FINANCIAL_REVIEWERS", "MANAGEMENT", "PAYMENT_EXECUTORS"]