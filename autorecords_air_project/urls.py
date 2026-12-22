"""autorecords_air_project/urls.py"""
from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from core.files import serve_protected_file
from core.api.client_errors import ClientErrorView
from core.views import health
from reports.api.views.approvals_views import DashboardApprovalsView

urlpatterns = [
    # Unauthenticated liveness check for uptime monitors and load balancers.
    path("healthz/", health, name="health"),
    # Signed, expiring download links for uploaded files (core/files.py).
    path("api/v1/files/<str:token>/", serve_protected_file, name="protected-file"),
    path("api/v1/client-errors/", ClientErrorView.as_view(), name="client-errors"),
    path("api/v1/dashboard/approvals/", DashboardApprovalsView.as_view(), name="dashboard-approvals"),

    path("api/v1/", include("accounts.api.urls")),
    path("api/v1/clients/", include("clients.api.urls")),
    path("api/v1/portal/", include("clients.api.portal_urls")),
    path("api/v1/programs/", include("programs.api.urls")),
    path("api/v1/finance/", include("finance.api.urls")),
    path("api/v1/hr/", include("hr.api.urls")),
    path("api/v1/requisitions/", include("requisitions.api.urls")),
    path("api/v1/reports/", include("reports.api.urls")),
    path("api/v1/notifications/", include("notifications.api.urls")),
    path("api/v1/messaging/", include("messaging.api.urls")),
    path("api/v1/products/", include("products.api.urls")),
    path("api/v1/logs/", include("logs.api.urls")),
    path("api/v1/outbox/", include("outbox.api.urls")),

]

# Only the API is served. The admin site is mounted only when
# ADMIN_ENABLED is set (on in development, off in production by default).
if settings.ADMIN_ENABLED:
    urlpatterns.append(path(settings.ADMIN_URL, admin.site.urls))

handler400 = "core.views.bad_request"
handler403 = "core.views.permission_denied"
handler404 = "core.views.not_found"
handler500 = "core.views.server_error"
