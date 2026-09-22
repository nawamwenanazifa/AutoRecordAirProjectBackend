"""clients/tests/factories.py"""
import factory

from clients.models import Client


class ClientFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Client

    company_name = factory.Sequence(lambda n: f"Client Company {n}")
    phone_number = factory.Sequence(lambda n: f"+2567000{n:05d}")