"""accounts/querysets/user_qs.py"""
from django.db.models import QuerySet


class UserQuerySet(QuerySet):
    def in_department(self, department_id):
        return self.filter(department_id=department_id)

    def with_role(self, role_slug: str):
        return self.filter(role__name=role_slug)

    def active_staff(self):
        return self.filter(is_active_staff=True, is_active=True)