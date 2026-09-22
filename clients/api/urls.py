from django.urls import include, path
from rest_framework.routers import DefaultRouter

from clients.api.views import ClientContactViewSet, ClientViewSet

router = DefaultRouter()
# Named prefixes must be registered before the empty "" prefix, or the
# router's regex matching for ClientViewSet swallows them.
router.register("contacts", ClientContactViewSet, basename="client-contact")
router.register("", ClientViewSet, basename="client")

urlpatterns = [path("", include(router.urls))]