from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.notifications.models import Notification

from .models import Event, EventReminderDelivery, RSVP


REMINDER_WINDOWS = (
    (EventReminderDelivery.Window.SEVEN_DAYS, timedelta(days=7), EventReminderDelivery.Channel.EMAIL, False),
    # WhatsApp is not configured in this deployment; use the configured email backend for the one-day reminder.
    (EventReminderDelivery.Window.ONE_DAY, timedelta(days=1), EventReminderDelivery.Channel.EMAIL, True),
    # No FCM device-token model exists yet; deliver the one-hour reminder in-app.
    (EventReminderDelivery.Window.ONE_HOUR, timedelta(hours=1), EventReminderDelivery.Channel.IN_APP, True),
    (EventReminderDelivery.Window.STARTED, timedelta(0), EventReminderDelivery.Channel.IN_APP, True),
)


def event_recipients(event, attendees_only):
    if attendees_only:
        return User.objects.filter(event_rsvps__event=event, event_rsvps__status=RSVP.Status.ATTENDING, is_active=True).distinct()
    roles = event.target_roles or [choice[0] for choice in User.Role.choices]
    recipients = User.objects.filter(role__in=roles, is_active=True)
    if not event.is_regional and event.branch_id:
        recipients = recipients.filter(branch_id=event.branch_id)
    if event.departments.exists():
        recipients = recipients.filter(department__in=event.departments.all())
    return recipients.distinct()


def send_event_reminder(event, user, window, channel):
    try:
        delivery, created = EventReminderDelivery.objects.get_or_create(
            event=event,
            recipient=user,
            channel=channel,
            window=window,
            defaults={"status": EventReminderDelivery.Status.PENDING},
        )
    except IntegrityError:
        return False
    if not created and delivery.status == EventReminderDelivery.Status.SENT:
        return False

    try:
        if channel == EventReminderDelivery.Channel.EMAIL:
            if not user.email:
                delivery.status = EventReminderDelivery.Status.FAILED
                delivery.error_message = "Recipient has no email address."
                delivery.save(update_fields=["status", "error_message"])
                return False
            send_mail(
                subject=f"Reminder: {event.title}",
                message=(
                    f"{event.title} starts {timezone.localtime(event.starts_at):%A, %B %d at %I:%M %p}.\n"
                    f"Venue: {event.venue or 'To be announced'}.\n\n"
                    f"{event.description or 'We hope to see you there.'}"
                ),
                from_email=getattr(settings, "DEFAULT_FROM_EMAIL", None),
                recipient_list=[user.email],
                fail_silently=False,
            )
        else:
            Notification.objects.create(
                recipient=user,
                event=event,
                title=f"Event reminder: {event.title}",
                message=f"{event.title} starts {timezone.localtime(event.starts_at):%A, %B %d at %I:%M %p} at {event.venue or 'the event venue'}.",
                channel=Notification.Channel.IN_APP,
                priority=Notification.Priority.NORMAL,
                metadata={"event_id": event.pk, "reminder_window": window},
            )
        delivery.status = EventReminderDelivery.Status.SENT
        delivery.delivered_at = timezone.now()
        delivery.error_message = ""
        delivery.save(update_fields=["status", "delivered_at", "error_message"])
    except Exception as exc:
        delivery.status = EventReminderDelivery.Status.FAILED
        delivery.error_message = str(exc)[:500]
        delivery.save(update_fields=["status", "error_message"])
        return False
    return True


@shared_task
def dispatch_event_reminders():
    """Dispatch due event reminders every quarter-hour; delivery rows deduplicate retries."""
    now = timezone.now()
    lookahead = timedelta(minutes=16)
    results = {"events_checked": 0, "deliveries_created": 0}
    upcoming = Event.objects.filter(
        is_active=True,
        status__in=[Event.Status.SCHEDULED, Event.Status.RESCHEDULED],
        starts_at__gte=now,
        starts_at__lte=now + timedelta(days=8),
    ).prefetch_related("departments")
    for event in upcoming:
        results["events_checked"] += 1
        for window, lead, channel, attendees_only in REMINDER_WINDOWS:
            due_at = event.starts_at - lead
            if now <= due_at <= now + lookahead:
                for recipient in event_recipients(event, attendees_only).iterator():
                    if send_event_reminder(event, recipient, window, channel):
                        results["deliveries_created"] += 1
    return results