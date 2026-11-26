"""
requisitions/api/filters.py
===========================
FilterSet for the Requisition module.
"""
import django_filters
from requisitions.models import Requisition

class RequisitionFilter(django_filters.FilterSet):
    class Meta:
        model = Requisition
        fields = {
            "status": ["exact"],
            "category": ["exact"],
            "department": ["exact"],
        }