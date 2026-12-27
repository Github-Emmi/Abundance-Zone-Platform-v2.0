from django.conf import settings
from django.db import models

from apps.branches.models import Branch


class Pledge(models.Model):
    class PledgeType(models.TextChoices):
        MONTHLY = "MONTHLY", "Monthly"
        PROJECT = "PROJECT", "Project"
        PROGRAM = "PROGRAM", "Program"
        SPECIAL = "SPECIAL", "Special"

    class Status(models.TextChoices):
        PLEDGED = "PLEDGED", "Pledged"
        PARTIALLY_PAID = "PARTIALLY_PAID", "Partially Paid"
        COMPLETED = "COMPLETED", "Completed"
        OVERDUE = "OVERDUE", "Overdue"
        CANCELLED = "CANCELLED", "Cancelled"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="pledges")
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name="pledges")
    pledge_type = models.CharField(max_length=24, choices=PledgeType.choices)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    amount_paid = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.PLEDGED)
    project = models.CharField(max_length=200, blank=True)
    description = models.TextField(blank=True)
    due_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        user_name = self.user.get_full_name() or self.user.username
        return f"Pledge — {user_name} — {self.amount}"


class Payment(models.Model):
    pledge = models.ForeignKey(Pledge, on_delete=models.CASCADE, related_name="payments")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    receipt = models.FileField(upload_to="finance/receipts", blank=True)
    receipt_data = models.JSONField(default=dict, blank=True)
    notes = models.CharField(max_length=500, blank=True)
    paid_at = models.DateTimeField()
    verified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-paid_at",)

    def __str__(self):
        return f"Payment — {self.pledge.user.get_full_name() or self.pledge.user.username} — {self.amount}"


class Transaction(models.Model):
    class Type(models.TextChoices):
        INCOME = "income", "Income"
        EXPENSE = "expense", "Expense"

    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name="transactions")
    transaction_type = models.CharField(max_length=16, choices=Type.choices)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    description = models.CharField(max_length=255)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    transaction_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-transaction_date", "-created_at")

    def __str__(self):
        return f"{self.get_transaction_type_display()} — {self.branch.name} — {self.amount}"
