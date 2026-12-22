from django.urls import include, path
from rest_framework.routers import SimpleRouter

from clients.api.views.portal_views import PortalInvoiceViewSet, PortalPaymentViewSet, PortalSummaryView

router = SimpleRouter()
router.register("invoices", PortalInvoiceViewSet, basename="portal-invoice")
router.register("payments", PortalPaymentViewSet, basename="portal-payment")

urlpatterns = [
    path("summary/", PortalSummaryView.as_view(), name="portal-summary"),
    path("", include(router.urls)),
]
