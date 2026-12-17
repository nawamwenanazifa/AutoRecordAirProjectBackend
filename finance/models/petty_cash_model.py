from django.conf import settings
from django.db import models
from core.files import RandomUploadPath
from core.validators.uploads import validate_document_upload
from core.models import BaseModel

class PettyCashFund(BaseModel):
    """Represents the physical cash box held by a custodian."""
    custodian = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="petty_cash_funds"
    )
    float_amount = models.DecimalField(max_digits=12, decimal_places=2, help_text="The fixed amount allocated.")
    balance = models.DecimalField(max_digits=12, decimal_places=2, help_text="The current cash on hand.")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.custodian.get_full_name() or self.custodian.username} - {self.balance}"

class PettyCashTransaction(BaseModel):
    """Represents either an expense (OUT) or a replenishment (IN)."""
    fund = models.ForeignKey(PettyCashFund, on_delete=models.CASCADE, related_name="transactions")
    date = models.DateField()
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    description = models.CharField(max_length=255)
    is_replenishment = models.BooleanField(default=False)
    receipt = models.FileField(upload_to=RandomUploadPath("petty_cash_receipts/%Y/%m"), validators=[validate_document_upload], null=True, blank=True)

    class Meta:
        ordering = ["-date", "-created_at"]

    def __str__(self):
        t_type = "Replenish" if self.is_replenishment else "Expense"
        return f"{t_type} - {self.amount} - {self.description}"