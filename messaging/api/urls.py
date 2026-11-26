from django.urls import include, path
from rest_framework.routers import DefaultRouter

from messaging.api.views import InternalMessageViewSet


router = DefaultRouter()
router.register("", InternalMessageViewSet, basename="internal-message")

urlpatterns = [path("", include(router.urls))]
