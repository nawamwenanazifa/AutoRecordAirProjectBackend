from django.urls import include, path
from rest_framework.routers import DefaultRouter

from products.api.views import EnrollmentViewSet, ProductViewSet

router = DefaultRouter()
router.register("enrollments", EnrollmentViewSet, basename="enrollment")
router.register("", ProductViewSet, basename="product")

urlpatterns = [path("", include(router.urls))]