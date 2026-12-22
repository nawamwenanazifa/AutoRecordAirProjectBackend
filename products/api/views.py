import logging

from django.db import IntegrityError, transaction
from django.contrib.auth import get_user_model
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated

from core.access import user_has_capability
from core.permissions import Capability
from core.services.audit import record_audit_log
from rest_framework.response import Response

from products.api.serializers import EnrollmentSerializer, ProductSerializer
from products.api.filters import EnrollmentFilter
from products.selectors import with_airtime_paid
from products.models import Enrollment, Product, EnrollmentStatus

try:
    from notifications.models import Notification
except ImportError:
    Notification = None

logger = logging.getLogger(__name__)

NOT_PAID_MESSAGE = (
    "This order is not fully paid yet. It can go to scheduling once accounts confirm the payment."
)
User = get_user_model()


def _audit_enrollment(enrollment, *, actor, event, **extra):
    record_audit_log(
        actor=actor, action=f"enrollment.{event}", entity="products.Enrollment", entity_id=enrollment.pk,
        extra={
            "client_id": enrollment.client_id, "client": enrollment.client.display_name,
            "product": enrollment.product.name, **extra,
        },
    )


class ProductViewSet(viewsets.ModelViewSet):
    """
    CRUD endpoint for front-desk sellable items
    (Advertisements, DJ Mentions, Announcements).
    """

    queryset = Product.objects.select_related("program__category")
    serializer_class = ProductSerializer
    filterset_fields = ["category", "is_active"]
    search_fields = ["name", "description"]
    ordering_fields = ["name", "price", "category", "created_at"]

    def get_permissions(self):
        # Everyone may read the price list; only management changes it.
        if self.action in {"list", "retrieve"}:
            return [IsAuthenticated()]
        return [Capability("product.manage")()]


class EnrollmentViewSet(viewsets.ModelViewSet):
    """
    Front-desk / self-service enrollment. One row = one order that will
    later be invoiced, paid, and approved per §E workflow.
    """

    queryset = Enrollment.objects.select_related("client", "product__program", "invoice").all()
    serializer_class = EnrollmentSerializer
    filterset_class = EnrollmentFilter
    search_fields = ["product__name", "notes"]
    ordering_fields = ["created_at", "booking_start", "status"]

    def get_queryset(self):
        return with_airtime_paid(super().get_queryset())

    def get_permissions(self):
        if self.action in {"list", "retrieve"}:
            return [Capability("enrollment.view")()]
        if self.action == "create":
            return [Capability("enrollment.create")()]
        if self.action == "destroy":
            return [Capability("enrollment.delete")()]
        if self.action == "confirm":
            # The view also enforces maker-checker (not your own enrollment).
            return [Capability("enrollment.confirm")()]
        # partial_update / update / ready_for_scheduling: desk and production staff.
        return [Capability("enrollment.update")()]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        key = request.headers.get("Idempotency-Key")
        if key and len(key) > 100:
            raise ValidationError({"Idempotency-Key": "Must be 100 characters or fewer."})

        try:
            with transaction.atomic():
                # Check for existing enrollment if idempotency key is provided
                if key:
                    existing = Enrollment.objects.filter(
                        idempotency_key=key, created_by=request.user
                    ).first()
                    if existing:
                        return Response(self.get_serializer(existing).data)

                # Save the enrollment directly. The signal will notify Production.
                enrollment = serializer.save(
                    idempotency_key=key or None,
                    created_by=request.user,
                    updated_by=request.user,
                    enrolled_by=request.user,  # Track who created it
                )

                _audit_enrollment(
                    enrollment, actor=request.user, event="created",
                    quantity=enrollment.quantity, total=enrollment.total_bill,
                )

                # Notify Accountants that a new enrollment needs confirmation
                if Notification:
                    from accounts.models import User
                    client_name = getattr(enrollment.client, 'display_name', str(enrollment.client))
                    for accountant in User.objects.filter(role__name__in=["accountant", "finance"]):
                        Notification.objects.create(
                            recipient=accountant,
                            title=f"New enrollment #{enrollment.id} needs confirmation",
                            message=f"{client_name} enrolled in {enrollment.product.name} (Qty: {enrollment.quantity}). Total: UGX {enrollment.total_bill:,.0f}.",
                            link=f"/enrollment/{enrollment.id}"
                        )

        except IntegrityError:
            # A simultaneous retry may race the initial lookup. The unique
            # idempotency key makes the first committed request authoritative.
            if key:
                existing = Enrollment.objects.filter(
                    idempotency_key=key, created_by=request.user
                ).first()
                if existing:
                    return Response(self.get_serializer(existing).data)
            raise
        except Exception as e:
            logger.exception("Enrollment could not be saved")
            return Response(
                {"detail": "Enrollment could not be completed. Please retry the request."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        headers = self.get_success_headers(serializer.data)
        return Response(serializer.data, status=status.HTTP_201_CREATED, headers=headers)

    @transaction.atomic
    def perform_update(self, serializer):
        before = {f: getattr(serializer.instance, f) for f in serializer.validated_data}
        enrollment = serializer.save()
        changed = sorted(f for f, old in before.items() if getattr(enrollment, f) != old)
        if changed:
            extra = {"changed_fields": changed}
            if "status" in changed:
                extra.update(previous_status=before["status"], new_status=enrollment.status)
            _audit_enrollment(enrollment, actor=self.request.user, event="updated", **extra)

    @transaction.atomic
    def perform_destroy(self, instance):
        instance.delete(user=self.request.user)
        _audit_enrollment(instance, actor=self.request.user, event="deleted")

    def partial_update(self, request, *args, **kwargs):
        instance = self.get_object()
        old_status = instance.status
        new_status = request.data.get("status")
        if new_status and new_status != old_status:
            if new_status == EnrollmentStatus.CONFIRMED:
                return Response(
                    {"error": "Use the confirm action: an accountant must confirm, not the person who enrolled."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if old_status in {EnrollmentStatus.CANCELLED, EnrollmentStatus.COMPLETED}:
                return Response(
                    {"error": f"A {instance.get_status_display().lower()} enrollment cannot change status."},
                    status=status.HTTP_409_CONFLICT,
                )
            if new_status in {EnrollmentStatus.READY_FOR_SCHEDULING, EnrollmentStatus.SCHEDULED} and old_status in {
                EnrollmentStatus.RECEIVED, EnrollmentStatus.PROCESSED,
            }:
                return Response(
                    {"error": "An enrollment must be confirmed by an accountant before it can be scheduled."},
                    status=status.HTTP_409_CONFLICT,
                )
            if new_status in {EnrollmentStatus.READY_FOR_SCHEDULING, EnrollmentStatus.SCHEDULED} and not instance.airtime_paid:
                return Response({"error": NOT_PAID_MESSAGE}, status=status.HTTP_409_CONFLICT)
        response = super().partial_update(request, *args, **kwargs)
        instance.refresh_from_db()

        # If status changed to READY_FOR_SCHEDULING, notify stakeholders
        if old_status != instance.status and instance.status == EnrollmentStatus.READY_FOR_SCHEDULING and Notification:
            client_name = getattr(instance.client, 'display_name', str(instance.client))
            link = f"/enrollment/{instance.id}"
            
            # 1. Notify Schedulers
            for user in User.objects.filter(role__name__in=['production_manager', 'programs_director']):
                Notification.objects.create(recipient=user, title="Ad Ready for Scheduling", message=f"{client_name}'s ad ({instance.product.name}) is ready to be scheduled.", link=link)
                
            # 2. Notify Accountants
            for user in User.objects.filter(role__name='accountant'):
                Notification.objects.create(recipient=user, title="Ad Ready for Scheduling", message=f"{client_name}'s ad is ready for scheduling.", link=link)
                
            # 3. Notify Station Manager / Director
            for role in ['station_manager', 'director']:
                for user in User.objects.filter(role__name=role):
                    Notification.objects.create(recipient=user, title="Ad Ready for Scheduling", message=f"{client_name}'s ad is ready for scheduling.", link=link)
                    
            # 4. Notify Client (if they have a linked user account)
            for login in instance.client.portal_users.filter(is_active=True, has_system_access=True):
                Notification.objects.create(recipient=login, title="Ad Ready", message=f"Your ad for {instance.product.name} is ready and will be scheduled soon.")

        return response

    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        """
        POST /products/enrollments/{id}/confirm/ — Accountant confirms.
        Enforces Maker-Checker: Cashier creates, Accountant confirms.
        """
        enrollment = self.get_object()
        
        if enrollment.status not in (EnrollmentStatus.RECEIVED, EnrollmentStatus.PROCESSED):
            return Response(
                {"error": "Only 'Received' or 'Processed' enrollments can be confirmed."},
                status=400
            )
        
        # Maker-Checker: Cannot confirm own enrollment
        if enrollment.enrolled_by_id and enrollment.enrolled_by_id == request.user.id:
            return Response(
                {"error": "You cannot confirm an enrollment you created yourself. (Maker-Checker rule)"},
                status=403
            )
        
        enrollment.status = EnrollmentStatus.CONFIRMED
        enrollment.confirmed_by = request.user
        with transaction.atomic():
            enrollment.save()
            _audit_enrollment(enrollment, actor=request.user, event="confirmed")
        
        # Notify the Programs Director and Production Manager
        if Notification:
            directors = User.objects.filter(role__name__in=["programs_director", "production_manager", "station_manager"])
            client_name = getattr(enrollment.client, 'display_name', str(enrollment.client))
            for d in directors:
                Notification.objects.create(
                    recipient=d,
                    title=f"Enrollment #{enrollment.id} confirmed by Accountant",
                    message=f"{client_name} enrolled in {enrollment.product.name}. Ready for scheduling review.",
                    link=f"/enrollment/{enrollment.id}"
                )
        
        return Response({
            "message": "Enrollment confirmed.",
            "status": enrollment.status,
            "confirmed_by": request.user.get_full_name() or request.user.username
        })

    @action(detail=True, methods=["post"])
    def ready_for_scheduling(self, request, pk=None):
        """
        POST /products/enrollments/{id}/ready_for_scheduling/
        Moves a confirmed enrollment to ready for scheduling.
        """
        enrollment = self.get_object()
        
        if enrollment.status != EnrollmentStatus.CONFIRMED:
            return Response(
                {"error": "Only confirmed enrollments can be marked ready for scheduling."},
                status=400
            )
        
        if not enrollment.airtime_paid:
            return Response({"error": NOT_PAID_MESSAGE}, status=status.HTTP_409_CONFLICT)

        enrollment.status = EnrollmentStatus.READY_FOR_SCHEDULING
        with transaction.atomic():
            enrollment.save()
            _audit_enrollment(enrollment, actor=request.user, event="ready_for_scheduling")
        return Response({"message": "Ready for scheduling.", "status": enrollment.status})