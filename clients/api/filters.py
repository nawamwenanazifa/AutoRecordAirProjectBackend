"""clients/api/filters.py"""
import django_filters

from clients.models import Client


class ClientFilterSet(django_filters.FilterSet):
    class Meta:
        model = Client
        fields = ["status", "client_type"]