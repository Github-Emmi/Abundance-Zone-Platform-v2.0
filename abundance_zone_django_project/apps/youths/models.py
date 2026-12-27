from django.conf import settings
from django.db import models

from apps.branches.models import Branch
from apps.departments.models import Department


class Youth(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACTIVE = "ACTIVE", "Active"
        AT_RISK = "AT_RISK", "At Risk"
        INACTIVE = "INACTIVE", "Inactive"
        SUSPENDED = "SUSPENDED", "Suspended"
        ARCHIVED = "ARCHIVED", "Archived"
        REJECTED = "REJECTED", "Rejected"
        TERMINATED = "TERMINATED", "Terminated"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="youth_profile")
    branch = models.ForeignKey(Branch, on_delete=models.PROTECT, related_name="youths")
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name="youths")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    gender = models.CharField(max_length=24, blank=True, choices=[("FEMALE", "Female"), ("MALE", "Male"), ("OTHER", "Other"), ("PREFER_NOT_TO_SAY", "Prefer not to say")])
    date_of_birth = models.DateField(null=True, blank=True)
    address = models.TextField(blank=True)
    is_worker = models.BooleanField(default=False)
    joined_at = models.DateField(auto_now_add=True)
    engagement_score = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    risk_score = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    photo = models.ImageField(upload_to="youths/photos", blank=True)

    def save(self, *args, **kwargs):
        if self.user_id:
            self.user.branch = self.branch
            self.user.department = self.department
            self.user.save(update_fields=["branch", "department"])
        super().save(*args, **kwargs)

    def __str__(self):
        return self.user.get_full_name() or self.user.username

    @property
    def photo_is_available(self):
        if not self.photo or not self.photo.name:
            return False
        try:
            return self.photo.storage.exists(self.photo.name)
        except (OSError, ValueError):
            return False
