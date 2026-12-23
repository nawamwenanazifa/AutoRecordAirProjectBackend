"""
requisitions/services/__init__.py
=================================

Public API of the Requisition services package.

Views import from here, never from individual service files. This
keeps the import surface stable if the internal file layout changes.
"""
from requisitions.services.requisition_comment_service import (  # noqa: F401
    add_comment,
    delete_comment,
)
from requisitions.services.requisition_document_service import (  # noqa: F401
    attach_document,
    remove_document,
)
from requisitions.services.requisition_service import (  # noqa: F401
    create_requisition,
    update_draft,
)
from requisitions.services.requisition_threshold_service import (  # noqa: F401
    extra_approve,
    get_requisition_settings,
    needs_extra_approval,
    set_extra_approval_amount,
)
from requisitions.services.requisition_workflow_service import (  # noqa: F401
    close_requisition,
    director_authorize,
    director_decline,
    execute_payment,
    finance_forward_to_station_manager,
    finance_receive,
    finance_return,
    finance_send_to_director,
    register_finance_reservation_hook,
    register_notification_hook,
    station_manager_approve,
    station_manager_decline,
    submit_requisition,
)

__all__ = [
    # Comments
    "add_comment",
    "delete_comment",
    # Documents
    "attach_document",
    "remove_document",
    # Draft management
    "create_requisition",
    "update_draft",
    # Workflow — ordered by lifecycle stage
    "submit_requisition",
    "finance_receive",
    "finance_return",
    "finance_forward_to_station_manager",
    "station_manager_approve",
    "station_manager_decline",
    "finance_send_to_director",
    "extra_approve",
    "director_authorize",
    "director_decline",
    "execute_payment",
    "close_requisition",
    # Threshold rule
    "get_requisition_settings",
    "needs_extra_approval",
    "set_extra_approval_amount",
    # Hook registration (called by downstream modules at AppConfig.ready)
    "register_finance_reservation_hook",
    "register_notification_hook",
]