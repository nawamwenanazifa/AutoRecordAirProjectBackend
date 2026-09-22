"""clients/api/permissions.py - module-specific permission wiring on
top of core's generic classes."""
from core.constants.permissions.clients_permissions import ClientPermission
from core.permissions import Permission

CanViewClients = Permission(ClientPermission.VIEW_CLIENT)
CanCreateClients = Permission(ClientPermission.CREATE_CLIENT)
CanUpdateClients = Permission(ClientPermission.UPDATE_CLIENT)
CanChangeClientStatus = Permission(ClientPermission.CHANGE_CLIENT_STATUS)