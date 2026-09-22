from django.test import TestCase

from accounts.tests.factories import RoleFactory, UserFactory


class UserModelTests(TestCase):
    def test_active_role_slugs_reflects_assigned_role(self):
        role = RoleFactory(name="finance")
        user = UserFactory(role=role)
        self.assertEqual(user.active_role_slugs, frozenset({"finance"}))

    def test_active_role_slugs_empty_without_role(self):
        user = UserFactory(role=None)
        self.assertEqual(user.active_role_slugs, frozenset())