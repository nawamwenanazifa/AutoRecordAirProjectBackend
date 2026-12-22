"""products/api/filters.py — querystring filters for client orders."""
from django_filters import rest_framework as filters

from products.models import Enrollment


class EnrollmentFilter(filters.FilterSet):
    # Annotated by products.selectors.with_airtime_paid.
    airtime_paid = filters.BooleanFilter(field_name="airtime_paid")

    class Meta:
        model = Enrollment
        fields = ["status", "source", "client", "product"]
