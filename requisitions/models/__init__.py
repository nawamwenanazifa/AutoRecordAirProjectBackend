"""
requisitions/models/__init__.py
===============================

Public exports of the Requisition models package.

Order matters: Requisition is defined first because the three related
models (comment, status-change, document) each FK into it. If you
reorder this list, Django's model registry will still resolve the FK
strings (they're lazily resolved), but the __init__ import order
determines which model is built first, and building the child models
before the parent produces noisier errors when something is wrong.
"""
from requisitions.models.requisition_model import Requisition  # noqa: F401
from requisitions.models.requisition_comment_model import (  # noqa: F401
    RequisitionComment,
)
from requisitions.models.requisition_document_model import (  # noqa: F401
    RequisitionDocument,
)
from requisitions.models.requisition_status_change_model import (  # noqa: F401
    RequisitionStatusChange,
)
from requisitions.models.requisition_settings_model import (  # noqa: F401
    RequisitionSettings,
)

__all__ = [
    "Requisition",
    "RequisitionComment",
    "RequisitionDocument",
    "RequisitionSettings",
    "RequisitionStatusChange",
]