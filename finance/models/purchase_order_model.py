from django.conf import settings
from django.db import models, transaction
from core.files import RandomUploadPath
from core.validators.uploads import validate_document_upload
from decimal import Decimal
from core.models import BaseModel


class PurchaseOrderStatus(models.TextChoices):
    PENDING = "pending", "Pending Accountant Review"
    CASH_APPROVED = "cash_approved", "Approved (Cash)"
    INVOICED = "invoiced", "Invoiced (Awaiting Payment Order)"
    AUTHORIZED = "authorized", "Authorized by Director/Manager"
    PAYMENT_RECEIVED = "payment_received", "Payment Received"
    READY = "ready", "Ready for Scheduling"
    REJECTED = "rejected", "Rejected"


class PurchaseOrderSequence(models.Model):
    singleton = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    next_number = models.PositiveIntegerField(default=1)


class PurchaseOrder(BaseModel):
    po_number = models.CharField(max_length=20, unique=True, null=True, blank=True, editable=False)
    enrollment = models.OneToOneField(
        "products.Enrollment",
        related_name="purchase_order",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    client = models.ForeignKey("clients.Client", on_delete=models.CASCADE)
    program = models.ForeignKey("programs.Program", on_delete=models.CASCADE)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    manual_order_no = models.CharField(max_length=50, blank=True)
    client_ack_name = models.CharField(max_length=150, blank=True)
    client_ack_title = models.CharField(max_length=100, blank=True)
    client_ack_date = models.DateField(null=True, blank=True)
    payment_reference = models.CharField(max_length=100, blank=True)
    
    status = models.CharField(
        max_length=30, choices=PurchaseOrderStatus.choices, 
        default=PurchaseOrderStatus.PENDING, db_index=True
    )
    
    # Method chosen by Accountant
    payment_method = models.CharField(
        max_length=20, blank=True, 
        help_text="Cash or Invoicing"
    )
    
    # Approval tracking
    accountant_notes = models.TextField(blank=True)
    manager_authorized = models.BooleanField(default=False)
    director_authorized = models.BooleanField(default=False)
    
    # Document upload
    supporting_document = models.FileField(
        upload_to=RandomUploadPath("purchase_orders/%Y/%m"), validators=[validate_document_upload], null=True, blank=True
    )
    
    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if self._state.adding and not self.po_number:
            using = kwargs.get("using") or "default"
            with transaction.atomic(using=using):
                sequence = PurchaseOrderSequence.objects.using(using).select_for_update().get(singleton=1)
                self.po_number = f"PO-{sequence.next_number:04d}"
                sequence.next_number += 1
                sequence.save(using=using, update_fields=["next_number"])
                return super().save(*args, **kwargs)
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.po_number or self.pk} - {self.client.display_name} ({self.status})"


class PurchaseOrderItemType(models.TextChoices):
    PRODUCT = "product", "Product"
    PROGRAM = "program", "Program"
    SERVICE = "service", "Service"
    ADVERT = "advert", "Advert"
    DJ_MENTION = "dj_mention", "DJ Mention/Endorsement"
    ANNOUNCEMENT = "announcement", "Announcement"
    SPONSORSHIP = "sponsorship", "Sponsorship"
    ACTIVATION = "activation", "Activation"
    INTERVIEW = "interview", "Interview"
    TALK_SHOW = "talk_show", "Talk Show"
    OTHER = "other", "Other"


class PurchaseOrderItem(models.Model):
    purchase_order = models.ForeignKey(PurchaseOrder, related_name="items", on_delete=models.CASCADE)
    description = models.CharField(max_length=255)
    item_type = models.CharField(max_length=20, choices=PurchaseOrderItemType.choices)
    product = models.ForeignKey("products.Product", null=True, blank=True, on_delete=models.SET_NULL)
    program = models.ForeignKey("programs.Program", null=True, blank=True, on_delete=models.SET_NULL)
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    line_total = models.DecimalField(max_digits=14, decimal_places=2, editable=False)
    other_specify = models.CharField(max_length=255, blank=True)
    tax_rate = models.DecimalField(max_digits=7, decimal_places=4, default=settings.DEFAULT_TAX_RATE)
    tax_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0, editable=False)
    line_total_with_tax = models.DecimalField(max_digits=14, decimal_places=2, default=0, editable=False)

    def save(self, *args, **kwargs):
        self.line_total = self.quantity * self.unit_price
        self.tax_amount = (self.line_total * self.tax_rate / 100).quantize(Decimal("0.01"))
        self.line_total_with_tax = self.line_total + self.tax_amount
        update_fields = kwargs.get("update_fields")
        if update_fields is not None:
            kwargs["update_fields"] = set(update_fields) | {"line_total", "tax_amount", "line_total_with_tax"}
        super().save(*args, **kwargs)
