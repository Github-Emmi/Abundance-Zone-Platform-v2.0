from django.conf import settings
from django.db import models

from apps.events.models import Event


class Attendance(models.Model):
    class Status(models.TextChoices):
        PENDING_CHECK_IN = "PENDING_CHECK_IN", "Pending Check-in"
        CHECKED_IN = "CHECKED_IN", "Checked In"
        PRESENT = "PRESENT", "Present"
        EARLY_DEPARTURE = "EARLY_DEPARTURE", "Early Departure"
        ABSENT = "ABSENT", "Absent"
        EXCUSED = "EXCUSED", "Excused"
        LATE = "LATE", "Late"

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="attendance_records")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="attendance_records")
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.PRESENT)
    checked_in_at = models.DateTimeField(null=True, blank=True)
    checked_out_at = models.DateTimeField(null=True, blank=True)
    method = models.CharField(max_length=32, default="manual")
    qr_token = models.CharField(max_length=128, blank=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="attendance_recorded")

    class Meta:
        unique_together = [("event", "user")]
        ordering = ["-checked_in_at"]

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} · {self.event.title} · {self.get_status_display()}"
