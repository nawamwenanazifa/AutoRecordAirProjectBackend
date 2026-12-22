"""
requisitions/api/urls.py
========================

The Requisition module has a single resource with a rich action set.
Everything is mounted under /api/v1/requisitions/.

Route table
-----------
    GET    /requisitions/                             list
    GET    /requisitions/{id}/                        detail (with timeline)
    GET/PATCH /requisitions/settings/                 amount from which an extra approval is needed
    POST   /requisitions/create/                      create draft
    PATCH  /requisitions/{id}/update_draft/           edit draft
    POST   /requisitions/{id}/submit/                 DRAFT → SUBMITTED
    POST   /requisitions/{id}/finance_receive/        SUBMITTED → UNDER_FINANCE_REVIEW
    POST   /requisitions/{id}/finance_forward_to_sm/  UNDER_FINANCE_REVIEW → SENT_TO_STATION_MANAGER
    POST   /requisitions/{id}/sm_approve/             SENT_TO_STATION_MANAGER → APPROVED_BY_SM
    POST   /requisitions/{id}/sm_decline/             SENT_TO_STATION_MANAGER → DECLINED_BY_SM
    POST   /requisitions/{id}/finance_send_to_director/  APPROVED_BY_SM → SENT_TO_DIRECTOR
    POST   /requisitions/{id}/director_authorize/     SENT_TO_DIRECTOR → AUTHORIZED
    POST   /requisitions/{id}/extra_approve/          second approval of a large amount
    POST   /requisitions/{id}/director_decline/       SENT_TO_DIRECTOR → DECLINED_BY_DIRECTOR
    POST   /requisitions/{id}/execute_payment/        AUTHORIZED → PAYMENT_PROCESSED
    POST   /requisitions/{id}/close/                  PAYMENT_PROCESSED → CLOSED
    POST   /requisitions/{id}/comment/                add comment
    POST   /requisitions/{id}/attach_document/        multipart file upload

The action names on the URL mirror the service function names — if you
can find a service function, the URL path is predictable from its
name.
"""
from django.urls import include, path
from rest_framework.routers import SimpleRouter

from requisitions.api.views import RequisitionSettingsView, RequisitionViewSet

router = SimpleRouter()
router.register("", RequisitionViewSet, basename="requisition")

urlpatterns = [
    path("settings/", RequisitionSettingsView.as_view(), name="requisition-settings"),
    path("", include(router.urls)),
]
