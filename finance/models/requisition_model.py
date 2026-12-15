from django.db import models
from django.conf import settings
from core.models import BaseModel

class Requisition(BaseModel):
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('submitted', 'Submitted to Finance'),
        ('finance_review', 'Under Finance Review'),
        ('sent_to_sm', 'Sent to Station Manager'),
        ('sm_declined', 'Declined by Station Manager'),
        ('sm_approved', 'Approved by Station Manager'),
        ('sent_to_director', 'Sent to Director'),
        ('director_declined', 'Declined by Director'),
        ('authorized', 'Authorized (Ready for Payment)'),
        ('paid', 'Payment Processed'),
        ('closed', 'Closed'),
    ]

    requestor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="requisitions")
    department = models.CharField(max_length=100)
    category = models.CharField(max_length=100)
    description = models.TextField()
    justification = models.TextField()
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='draft')
    
    # Supporting Document
    attachment = models.FileField(upload_to="requisitions/", null=True, blank=True)

    # Review Fields (Comments)
    finance_comment = models.TextField(blank=True, null=True)
    sm_comment = models.TextField(blank=True, null=True)
    director_comment = models.TextField(blank=True, null=True)
    
    # Payment Fields
    payment_reference = models.CharField(max_length=100, blank=True, null=True)
    payment_date = models.DateField(blank=True, null=True)

    class Meta:
        ordering = ["-created_at"]