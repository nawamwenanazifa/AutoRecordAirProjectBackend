import logging

from django.db import IntegrityError, transaction
from rest_framework import status, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from products.api.serializers import EnrollmentSerializer, ProductSerializer
from products.models import Enrollment, Product
from finance.models import PurchaseOrder, PurchaseOrderItem, PurchaseOrderItemType

logger = logging.getLogger(__name__)


class ProductViewSet(viewsets.ModelViewSet):
    """
    CRUD endpoint for front-desk sellable items
    (Advertisements, DJ Mentions, Announcements).
    """

    queryset = Product.objects.all()
    serializer_class = ProductSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["category", "is_active"]
    search_fields = ["name", "description"]
    ordering_fields = ["name", "price", "category", "created_at"]


class EnrollmentViewSet(viewsets.ModelViewSet):
    """
    Front-desk / self-service enrollment. One row = one order that will
    later be invoiced, paid, and approved per §E workflow.
    """

    queryset = Enrollment.objects.select_related("client", "product").all()
    serializer_class = EnrollmentSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["status", "source", "client", "product"]
    search_fields = ["product__name", "notes"]
    ordering_fields = ["created_at", "booking_start", "status"]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        key = request.headers.get("Idempotency-Key")
        if key and len(key) > 100:
            raise ValidationError({"Idempotency-Key": "Must be 100 characters or fewer."})

        try:
            with transaction.atomic():
                if key:
                    existing = Enrollment.objects.filter(
                        idempotency_key=key, created_by=request.user
                    ).first()
                    if existing:
                        return Response(self.get_serializer(existing).data)

                enrollment = serializer.save(
                    idempotency_key=key or None,
                    created_by=request.user,
                    updated_by=request.user,
                )
                product = enrollment.product
                if product.program_id:
                    purchase_order = PurchaseOrder.objects.create(
                        enrollment=enrollment,
                        client=enrollment.client,
                        program=product.program,
                        amount=product.final_price * enrollment.quantity,
                        created_by=request.user,
                        updated_by=request.user,
                    )
                    PurchaseOrderItem.objects.create(
                        purchase_order=purchase_order,
                        description=product.name,
                        item_type={
                            "advert": PurchaseOrderItemType.ADVERT,
                            "dj_mention": PurchaseOrderItemType.DJ_MENTION,
                            "announcement": PurchaseOrderItemType.ANNOUNCEMENT,
                        }.get(product.category, PurchaseOrderItemType.PRODUCT),
                        product=product,
                        program=product.program,
                        quantity=enrollment.quantity,
                        unit_price=product.final_price,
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
        except Exception:
            logger.exception("Enrollment and its Purchase Order could not be saved")
            return Response(
                {"detail": "Enrollment could not be completed. Please retry the request."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        headers = self.get_success_headers(serializer.data)
        return Response(serializer.data, status=status.HTTP_201_CREATED, headers=headers)
