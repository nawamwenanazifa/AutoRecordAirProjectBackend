from django.urls import include, path
from rest_framework.routers import SimpleRouter

from messaging.api.views import InternalMessageViewSet


router = SimpleRouter()
router.register("", InternalMessageViewSet, basename="internal-message")

urlpatterns = [path("", include(router.urls))]
