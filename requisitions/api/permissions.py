"""
requisitions/api/permissions.py
===============================
Permission classes for the Requisition workflow.
"""
from rest_framework.permissions import BasePermission


class CanCreateRequisition(BasePermission):
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated


class CanReviewRequisition(BasePermission):
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated


class CanApproveRequisition(BasePermission):
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated


class CanAuthorizePayment(BasePermission):
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated


class CanExecutePayment(BasePermission):
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated