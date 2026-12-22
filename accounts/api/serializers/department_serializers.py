from rest_framework import serializers

from accounts.models import Department


class DepartmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = ["id", "name", "code", "head", "is_active"]


class DepartmentDirectorySerializer(DepartmentSerializer):
    """The department list: also who heads it and how many work there.
    Needs the ``staff_count`` annotation from DepartmentViewSet."""

    head_name = serializers.CharField(source="head.get_full_name", read_only=True, default="")
    staff_count = serializers.IntegerField(read_only=True)

    class Meta(DepartmentSerializer.Meta):
        fields = DepartmentSerializer.Meta.fields + ["head_name", "staff_count"]
