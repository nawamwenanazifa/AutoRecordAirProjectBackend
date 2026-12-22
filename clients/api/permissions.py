"""clients/api/permissions.py — capabilities for the Clients module
(core/access/capabilities.py)."""
from core.permissions import Capability

CanViewClients = Capability("client.view")
CanWriteClients = Capability("client.manage")
CanChangeClientStatus = Capability("client.change_status")
CanDeleteClients = Capability("client.delete")
# One client's audit trail: the same people who may read the whole trail.
CanViewClientActivity = Capability("logs.audit")

__all__ = [
    "CanChangeClientStatus",
    "CanDeleteClients",
    "CanViewClientActivity",
    "CanViewClients",
    "CanWriteClients",
]
