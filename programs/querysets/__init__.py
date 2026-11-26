"""programs/querysets/__init__.py — re-exports."""
from programs.querysets.airtime_slot_qs import AirtimeSlotQuerySet  # noqa: F401
from programs.querysets.program_qs import ProgramQuerySet  # noqa: F401

__all__ = ["AirtimeSlotQuerySet", "ProgramQuerySet"]