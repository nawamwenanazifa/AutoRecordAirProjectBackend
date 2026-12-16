"""accounts/tests/factories.py"""
import factory

from accounts.models import Department, Role, User


class DepartmentFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Department

    name = factory.Sequence(lambda n: f"Department {n}")
    code = factory.Sequence(lambda n: f"D{n:03d}")


class RoleFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Role
        django_get_or_create = ("name",)

    name = "reception"
    can_view = True


class UserFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = User

    username = factory.Sequence(lambda n: f"user{n}")
    email = factory.Sequence(lambda n: f"user{n}@autorecordsair.test")
    department = factory.SubFactory(DepartmentFactory)
    role = factory.SubFactory(RoleFactory)
    # Factory users are system users; employees without a login are made
    # with has_system_access=False.
    has_system_access = True