from django.urls import include, path
from rest_framework.routers import DefaultRouter

from logs.api.views import AuditLogViewSet, BroadcastLogViewSet, StaffActivityLogViewSet

router = DefaultRouter()

# Register the staff activity log endpoint
router.register("audit", AuditLogViewSet, basename="audit-log")
router.register("staff-activity", StaffActivityLogViewSet, basename="staff-activity-log")

# Register the broadcast log endpoint (keep this last so it doesn't swallow the other route)
router.register("", BroadcastLogViewSet, basename="broadcast-log")

urlpatterns = [path("", include(router.urls))]