"""clients/api/permissions.py — capabilities for the Clients module
(core/access/capabilities.py)."""
from core.permissions import BaseAppPermission, Capability

CanViewClients = Capability("client.view")
CanWriteClients = Capability("client.manage")
CanChangeClientStatus = Capability("client.change_status")
CanDeleteClients = Capability("client.delete")
# One client's audit trail: the same people who may read the whole trail.
CanViewClientActivity = Capability("logs.audit")
CanManageClientLogins = Capability("client.manage_login")


class IsPortalClient(BaseAppPermission):
    """A client login that is tied to a client record."""

    def has_permission(self, request, view):
        from clients.selectors.portal import is_portal_user, portal_client
        from core.exceptions import PermissionDenied

        user = getattr(request, "user", None)
        if not (user and user.is_authenticated and is_portal_user(user)):
            return self.deny(request, view, "Only a client can open the client portal.")
        if portal_client(user) is None:
            raise PermissionDenied(
                message="Your login is not connected to a client account yet. Please contact the station.",
                code="CLIENT_NOT_LINKED",
            )
        return True


__all__ = [
    "CanManageClientLogins",
    "IsPortalClient",
    "CanChangeClientStatus",
    "CanDeleteClients",
    "CanViewClientActivity",
    "CanViewClients",
    "CanWriteClients",
]
