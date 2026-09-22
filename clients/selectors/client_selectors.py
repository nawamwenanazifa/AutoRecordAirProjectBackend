"""clients/selectors/client_selectors.py - read-only query functions
views call instead of building querysets inline."""
from clients.models import Client, ClientStatusChange


def get_client_by_id(client_id):
    return Client.objects.filter(pk=client_id).first()


def list_clients(*, status=None, client_type=None, search=None):
    queryset = Client.objects.all()
    if status:
        queryset = queryset.by_status(status)
    if client_type:
        queryset = queryset.filter(client_type=client_type)
    if search:
        queryset = queryset.search(search)
    return queryset


def get_status_history(client_id):
    return ClientStatusChange.objects.filter(client_id=client_id)