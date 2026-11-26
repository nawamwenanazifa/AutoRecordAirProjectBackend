from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from clients.tests.factories import ClientFactory
from finance.models import PurchaseOrder, PurchaseOrderItem, PurchaseOrderStatus
from finance.api.serializers.purchase_order_serializers import PurchaseOrderSerializer
from programs.models import Program, ProgramCategory
from products.models import Enrollment, Product, ProductCategory


class EnrollmentPurchaseOrderIntegrationTests(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="reception-test", password="StrongPass!234"
        )
        self.client.force_authenticate(user=self.user)
        self.customer = ClientFactory(client_category="prepaid")
        category = ProgramCategory.objects.create(name="Integration category")
        self.program = Program.objects.create(
            name="Integration program",
            category=category,
            frequency="daily",
            amount=Decimal("0.00"),
            duration_minutes=30,
        )
        self.product = Product.objects.create(
            name="Integration product",
            program=self.program,
            category=ProductCategory.ADVERT,
            default_price=Decimal("100.00"),
            discount_percentage=Decimal("25.00"),
        )
        self.payload = {
            "client": str(self.customer.pk),
            "product": str(self.product.pk),
            "quantity": 3,
            "booking_start": "2026-12-01",
            "booking_end": "2026-12-02",
            "frequency": "daily",
            "times": ["10:00"],
            "source": "cashier",
        }
        self.url = "/api/v1/products/enrollments/"

    def test_purchase_order_item_tax_and_serializer_fields(self):
        po = PurchaseOrder.objects.create(client=self.customer, program=self.program, amount=Decimal("100.00"))
        item = PurchaseOrderItem.objects.create(
            purchase_order=po, description="Advert", item_type="advert", quantity=2,
            unit_price=Decimal("50.00"), tax_rate=Decimal("18.00"),
        )
        self.assertEqual(item.tax_amount, Decimal("18.00"))
        self.assertEqual(item.line_total_with_tax, Decimal("118.00"))
        po.manual_order_no = "BOOK-21"
        po.client_ack_name = "Client Name"
        po.payment_reference = "CHQ-12"
        po.save()
        data = PurchaseOrderSerializer(po).data
        self.assertEqual(data["manual_order_no"], "BOOK-21")
        self.assertEqual(data["client_ack_name"], "Client Name")
        self.assertEqual(data["payment_reference"], "CHQ-12")
        self.assertEqual(data["items"][0]["line_total_with_tax"], "118.00")

    def test_enrollment_creates_correct_pending_purchase_order(self):
        response = self.client.post(
            self.url, self.payload, format="json", HTTP_IDEMPOTENCY_KEY="integration-1"
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        enrollment = Enrollment.objects.get(pk=response.data["id"])
        purchase_order = PurchaseOrder.objects.get(enrollment=enrollment)
        self.assertEqual(PurchaseOrder.objects.count(), 1)
        self.assertEqual(purchase_order.client, self.customer)
        self.assertEqual(purchase_order.program, self.program)
        self.assertEqual(purchase_order.amount, Decimal("225.00"))
        self.assertEqual(purchase_order.status, PurchaseOrderStatus.PENDING)
        item = purchase_order.items.get()
        self.assertEqual(item.product, self.product)
        self.assertEqual(item.quantity, 3)
        self.assertEqual(item.unit_price, Decimal("75.00"))
        self.assertEqual(item.line_total, Decimal("225.00"))
        self.assertEqual(self.customer.client_category, "prepaid")
        self.assertEqual(response.data["purchase_order_id"], str(purchase_order.pk))

    def test_retry_with_same_idempotency_key_returns_original_enrollment_and_po(self):
        first = self.client.post(
            self.url, self.payload, format="json", HTTP_IDEMPOTENCY_KEY="retry-1"
        )
        retry = self.client.post(
            self.url, self.payload, format="json", HTTP_IDEMPOTENCY_KEY="retry-1"
        )

        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(retry.status_code, status.HTTP_200_OK)
        self.assertEqual(first.data["id"], retry.data["id"])
        self.assertEqual(Enrollment.objects.count(), 1)
        self.assertEqual(PurchaseOrder.objects.count(), 1)

    def test_purchase_order_failure_rolls_back_enrollment(self):
        with patch(
            "products.api.views.PurchaseOrder.objects.create",
            side_effect=RuntimeError("simulated PO write failure"),
        ):
            response = self.client.post(
                self.url,
                self.payload,
                format="json",
                HTTP_IDEMPOTENCY_KEY="rollback-1",
            )

        self.assertEqual(response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.assertEqual(Enrollment.objects.count(), 0)
        self.assertEqual(PurchaseOrder.objects.count(), 0)

    def test_product_without_program_saves_enrollment_without_purchase_order(self):
        self.product.program = None
        self.product.save(update_fields=["program"])

        response = self.client.post(self.url, self.payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIsNone(response.data["purchase_order_id"])
        self.assertEqual(Enrollment.objects.count(), 1)
        self.assertEqual(PurchaseOrder.objects.count(), 0)

    def test_postpaid_category_is_preserved(self):
        customer = ClientFactory(client_category="postpaid")
        payload = {**self.payload, "client": str(customer.pk)}

        response = self.client.post(
            self.url, payload, format="json", HTTP_IDEMPOTENCY_KEY="postpaid-1"
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        customer.refresh_from_db()
        self.assertEqual(customer.client_category, "postpaid")

    def test_manual_purchase_order_creation_and_queue_listing_still_work(self):
        response = self.client.post(
            "/api/v1/finance/purchase-orders/",
            {
                "client": str(self.customer.pk),
                "program": str(self.program.pk),
                "amount": "50.00",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["status"], PurchaseOrderStatus.PENDING)
        queue = self.client.get("/api/v1/finance/purchase-orders/")
        self.assertEqual(queue.status_code, status.HTTP_200_OK)
        self.assertEqual(len(queue.data["results"]), 1)
        queued_id = queue.data["results"][0]["id"]
        processed = self.client.post(
            f"/api/v1/finance/purchase-orders/{queued_id}/approve_cash/",
            {"notes": "Cash selected"},
            format="json",
        )
        self.assertEqual(processed.status_code, status.HTTP_200_OK)
        self.assertEqual(processed.data["status"], PurchaseOrderStatus.CASH_APPROVED)

    def test_purchase_orders_receive_sequential_display_numbers(self):
        purchase_orders = [
            PurchaseOrder.objects.create(
                client=self.customer,
                program=self.program,
                amount=Decimal("50.00"),
            )
            for _ in range(3)
        ]

        self.assertEqual(
            [purchase_order.po_number for purchase_order in purchase_orders],
            ["PO-0001", "PO-0002", "PO-0003"],
        )

    def test_purchase_order_queue_requires_authentication(self):
        self.client.force_authenticate(user=None)
        response = self.client.get("/api/v1/finance/purchase-orders/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
