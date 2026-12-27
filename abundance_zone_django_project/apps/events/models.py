from django.conf import settings
from django.db import models

from apps.branches.models import Branch


class Event(models.Model):
    class EventType(models.TextChoices):
        SUNDAY_SERVICE = "SUNDAY_SERVICE", "Sunday Service"
        BIBLE_STUDY = "BIBLE_STUDY", "Bible Study"
        WORKERS_MEETING = "WORKERS_MEETING", "Workers Meeting"
        REVIVAL_HOUR = "REVIVAL_HOUR", "Revival Hour"
        YOUTH_VIGIL = "YOUTH_VIGIL", "Youth Vigil"
        SPECIAL_EVENT = "SPECIAL_EVENT", "Special Event"
        REGIONAL_MEETING = "REGIONAL_MEETING", "Regional Meeting"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        SCHEDULED = "SCHEDULED", "Scheduled"
        RESCHEDULED = "RESCHEDULED", "Rescheduled"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"
        ARCHIVED = "ARCHIVED", "Archived"

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="events")
    event_type = models.CharField(max_length=32, choices=EventType.choices, default=EventType.SPECIAL_EVENT)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField(null=True, blank=True)
    venue = models.CharField(max_length=200, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    capacity = models.PositiveIntegerField(null=True, blank=True, default=None)
    is_recurring = models.BooleanField(default=False)
    is_regional = models.BooleanField(default=False)
    target_roles = models.JSONField(default=list, blank=True)
    departments = models.ManyToManyField("departments.Department", blank=True, related_name="events")
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-starts_at"]

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.is_regional and self.branch_id:
            raise ValidationError({"branch": "Regional events must not be assigned to a single branch."})
        if not self.is_regional and not self.branch_id:
            raise ValidationError({"branch": "Select a branch for branch-specific events."})
        if self.ends_at and self.ends_at <= self.starts_at:
            raise ValidationError({"ends_at": "Event end time must be after its start time."})
        if self.status == self.Status.COMPLETED and self.capacity is None:
            raise ValidationError({"capacity": "Capacity is required when an event is Completed."})

    def __str__(self):
        return f"{self.title} · {self.starts_at:%b %d, %Y}"


class RSVP(models.Model):
    class Status(models.TextChoices):
        ATTENDING = "ATTENDING", "Attending"
        MAYBE = "MAYBE", "Maybe"
        NOT_ATTENDING = "NOT_ATTENDING", "Not Attending"

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="rsvps")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="event_rsvps")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ATTENDING)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=("event", "user"), name="unique_event_rsvp_per_user")]


class EventReminderDelivery(models.Model):
    class Channel(models.TextChoices):
        EMAIL = "EMAIL", "Email"
        IN_APP = "IN_APP", "In app"

    class Window(models.TextChoices):
        SEVEN_DAYS = "SEVEN_DAYS", "7 days before"
        ONE_DAY = "ONE_DAY", "1 day before"
        ONE_HOUR = "ONE_HOUR", "1 hour before"
        STARTED = "STARTED", "At event start"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        SENT = "SENT", "Sent"
        FAILED = "FAILED", "Failed"

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="reminder_deliveries")
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="event_reminder_deliveries")
    channel = models.CharField(max_length=16, choices=Channel.choices)
    window = models.CharField(max_length=16, choices=Window.choices)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    error_message = models.CharField(max_length=500, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-delivered_at"]
        constraints = [models.UniqueConstraint(fields=("event", "recipient", "channel", "window"), name="unique_event_reminder_delivery")]
