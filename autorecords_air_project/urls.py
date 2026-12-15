"""autorecords_air_project/urls.py"""
from django.contrib import admin
from django.urls import include, path
from dashboard_approvals import DashboardApprovalsView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/dashboard/approvals/", DashboardApprovalsView.as_view(), name="dashboard-approvals"),

    path("api/v1/", include("accounts.api.urls")),
    path("api/v1/clients/", include("clients.api.urls")),
    path("api/v1/programs/", include("programs.api.urls")),
    path("api/v1/finance/", include("finance.api.urls")),
    path("api/v1/hr/", include("hr.api.urls")),
    path("api/v1/requisitions/", include("requisitions.api.urls")),
    path("api/v1/reports/", include("reports.api.urls")),
    path("api/v1/notifications/", include("notifications.api.urls")),
    path("api/v1/messaging/", include("messaging.api.urls")),
    path("api/v1/products/", include("products.api.urls")),
    path("api/v1/logs/", include("logs.api.urls")),

]
