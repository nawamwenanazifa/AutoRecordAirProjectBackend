from django.db import models
from django.conf import settings
from core.models import BaseModel

# ============================================================
# PRODUCTS
# ============================================================

class ProductCategory(models.TextChoices):
    ADVERT = "advert", "Advertisement"
    DJ_MENTION = "dj_mention", "DJ Mention"
    ANNOUNCEMENT = "announcement", "Announcement"

class Product(BaseModel):
    name = models.CharField(max_length=150, db_index=True)
    program = models.ForeignKey(
        "programs.Program",
        related_name="products",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
    )
    category = models.CharField(
        max_length=20,
        choices=ProductCategory.choices,
        db_index=True,
    )
    default_price = models.DecimalField(
        max_digits=12, 
        decimal_places=2, 
        help_text="Standard price before discount"
    )
    discount_percentage = models.DecimalField(
        max_digits=5, 
        decimal_places=2, 
        default=0.00, 
        help_text="Percentage discount (0-100)"
    )
    description = models.TextField(blank=True)
    is_active = models.BooleanField(
        default=True, 
        db_index=True, 
        help_text="Soft delete flag"
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "Product"
        verbose_name_plural = "Products"
        indexes = [
            models.Index(
                fields=["category", "is_active"],
                name="product_cat_active_idx",
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.get_category_display()})"

    @property
    def final_price(self):
        """Calculate the price after applying the discount."""
        if self.discount_percentage > 0:
            return self.default_price * (1 - (self.discount_percentage / 100))
        return self.default_price


# ============================================================
# ENROLLMENT
# ============================================================

class EnrollmentFrequency(models.TextChoices):
    DAILY = "daily", "Daily"
    WEEKLY = "weekly", "Weekly"
    MONTHLY = "monthly", "Monthly"

class EnrollmentStatus(models.TextChoices):
    RECEIVED = "received", "Received & Unprocessed (Pending)"
    PROCESSED = "processed", "Processed / Pending Scheduling"
    CONFIRMED = "confirmed", "Accountant Confirmed"
    READY_FOR_SCHEDULING = "ready_for_scheduling", "Ready for Scheduling"
    SCHEDULED = "scheduled", "Assigned / Scheduled"
    COMPLETED = "completed", "Completed"
    CANCELLED = "cancelled", "Cancelled"

class EnrollmentSource(models.TextChoices):
    SELF = "self", "Self Enrollment"
    CASHIER = "cashier", "Cashier / Front Desk"

class Enrollment(BaseModel):
    idempotency_key = models.CharField(max_length=100, null=True, blank=True)
    client = models.ForeignKey(
        "clients.Client",
        on_delete=models.PROTECT,
        related_name="enrollments",
    )
    product = models.ForeignKey(
        "products.Product",
        on_delete=models.PROTECT,
        related_name="enrollments",
    )
    # Tracking who created and who confirmed
    serial_number = models.CharField(max_length=100, null=True, blank=True, help_text="Serial Number / SN")
    enrolled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name="enrollments_made"
    )
    confirmed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="enrollments_confirmed",
        help_text="Accountant who confirmed this enrollment."
    )
    
    quantity = models.PositiveIntegerField(default=1)
    booking_start = models.DateField()
    booking_end = models.DateField()
    frequency = models.CharField(
        max_length=20,
        choices=EnrollmentFrequency.choices,
        default=EnrollmentFrequency.DAILY,
    )
    times = models.JSONField(
        default=list,
        help_text="List of HH:MM strings, e.g. ['10:00', '17:00', '22:00']",
    )
    status = models.CharField(
        max_length=20,
        choices=EnrollmentStatus.choices,
        default=EnrollmentStatus.RECEIVED,
        db_index=True,
    )
    source = models.CharField(
        max_length=20,
        choices=EnrollmentSource.choices,
        default=EnrollmentSource.CASHIER,
        db_index=True,
    )
    invoice = models.ForeignKey(
        "finance.Invoice",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="enrollments",
    )
    airings_invoiced = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="How many airings the invoice was raised for. Empty for orders invoiced before this was recorded.",
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Enrollment"
        verbose_name_plural = "Enrollments"
        indexes = [
            models.Index(
                fields=["status", "source"],
                name="enroll_status_source_idx",
            ),
            models.Index(
                fields=["client", "-created_at"],
                name="enroll_client_date_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["created_by", "idempotency_key"],
                condition=models.Q(idempotency_key__isnull=False),
                name="unique_enrollment_request_per_user",
            ),
        ]

    @property
    def total_bill(self):
        """Auto-calculate: quantity × final price."""
        return float(self.quantity) * float(self.product.final_price)

    def __str__(self):
        client_name = self.client.display_name if self.client else "Unknown Client"
        product_name = self.product.name if self.product else "Unknown Product"
        return f"Enrollment #{self.pk} — {client_name} → {product_name} ({self.get_status_display()})"