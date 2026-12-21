from django.urls import include, path
from rest_framework.routers import SimpleRouter

from outbox.api.views import OutboundMessageViewSet

router = SimpleRouter()
router.register("messages", OutboundMessageViewSet, basename="outbound-message")

urlpatterns = [path("", include(router.urls))]
