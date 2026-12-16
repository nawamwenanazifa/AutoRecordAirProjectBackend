"""clients/api/permissions.py — capabilities for the Clients module
(core/access/capabilities.py)."""
from core.permissions import Capability

CanViewClients = Capability("client.view")
CanWriteClients = Capability("client.manage")
CanChangeClientStatus = Capability("client.change_status")
CanDeleteClients = Capability("client.delete")

__all__ = ["CanChangeClientStatus", "CanDeleteClients", "CanViewClients", "CanWriteClients"]
