from rest_framework import permissions, viewsets
from accounts.api.serializers.company_serializers import CompanySerializer, BranchSerializer
from accounts.models import Company, Branch
from core.constants.roles.role_groups import SYSTEM_ADMINS
from core.permissions.base import IsAuthenticatedAndActive, IsSuperUser, RoleRequired

class CompanyViewSet(viewsets.ModelViewSet):
    queryset = Company.objects.all()
    serializer_class = CompanySerializer
    # ONLY DTL / Superusers can create/modify Companies
    def get_permissions(self):
        if self.request.method in permissions.SAFE_METHODS:
            return [IsAuthenticatedAndActive()]
        return [IsSuperUser()]

class BranchViewSet(viewsets.ModelViewSet):
    serializer_class = BranchSerializer

    def get_permissions(self):
        if self.action in {"list", "retrieve"}:
            return [IsAuthenticatedAndActive()]
        return [RoleRequired(SYSTEM_ADMINS)()]

    def get_queryset(self):
        user = self.request.user
        # DTL/Superusers see all branches
        if user.is_superuser:
            return Branch.objects.all()
        # Company Admins only see their own company's branches
        if user.company:
            return Branch.objects.filter(company=user.company)
        return Branch.objects.none()

    def perform_create(self, serializer):
        user = self.request.user
        # If a Director creates a branch, force it to attach to their company
        if not user.is_superuser:
            serializer.save(company=user.company)
        else:
            serializer.save()
