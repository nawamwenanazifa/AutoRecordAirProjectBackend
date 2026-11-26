"""
reports/api/permissions.py
==========================
Permission classes for the Reports module.
"""
from rest_framework.permissions import BasePermission


class CanViewFinancialReports(BasePermission):
    """
    Allows access to financial reports (invoices, payments, expenses, etc.).
    """
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated


class CanViewOperationalReports(BasePermission):
    """
    Allows access to operational reports (programs, airtime, staff).
    """
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated