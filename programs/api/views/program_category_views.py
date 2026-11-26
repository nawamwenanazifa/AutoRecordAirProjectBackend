"""
programs/api/views/program_category_views.py
============================================

CRUD for ProgramCategory. Categories are configuration, not workflow —
they don't need approval. Only roles with CanCreateProgram /
CanUpdateProgram may write.
"""
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from programs.api.permissions import CanCreateProgram, CanUpdateProgram
from programs.api.serializers import ProgramCategorySerializer
from programs.models import ProgramCategory


class ProgramCategoryViewSet(viewsets.ModelViewSet):
    queryset = ProgramCategory.objects.all()
    serializer_class = ProgramCategorySerializer
    filterset_fields = ["is_active"]

    def get_permissions(self):
        if self.action in {"create"}:
            return [CanCreateProgram()]
        if self.action in {"update", "partial_update", "destroy"}:
            return [CanUpdateProgram()]
        return [IsAuthenticated()]