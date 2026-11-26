"""programs/managers/program_manager.py"""
from core.models import ActiveManager, AllObjectsManager
from programs.querysets.program_qs import ProgramQuerySet


class ActiveProgramManager(ActiveManager.from_queryset(ProgramQuerySet)):
    """Default manager — hides soft-deleted rows."""


class AllProgramManager(AllObjectsManager.from_queryset(ProgramQuerySet)):
    """Unfiltered manager — admin/audit only."""