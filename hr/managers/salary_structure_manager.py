"""
hr/managers/salary_structure_manager.py
=======================================

Active and All-Objects managers for SalaryStructure.
"""
from core.models import ActiveManager, AllObjectsManager
from hr.querysets.salary_structure_qs import SalaryStructureQuerySet


class ActiveSalaryStructureManager(ActiveManager.from_queryset(SalaryStructureQuerySet)):
    """Default manager — hides soft-deleted rows."""


class AllSalaryStructureManager(AllObjectsManager.from_queryset(SalaryStructureQuerySet)):
    """Unfiltered manager — includes soft-deleted rows. Admin/audit only."""