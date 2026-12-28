from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, Sum
from django.db.models.functions import TruncDay, TruncMonth
from django.utils import timezone

from apps.attendance.models import Attendance
from apps.branches.models import Branch
from apps.departments.models import Department
from apps.events.models import Event
from apps.finance.models import Payment, Pledge, Transaction
from apps.youths.models import Youth
from apps.ai.bible import DailyBibleVerseService


def percent_change(current, previous):
    if not previous:
        return 0.0
    return round(((current - previous) / previous) * 100, 2)


def dashboard_metrics(months=6, attendance_days=30):
    now = timezone.now()
    current_month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    previous_month = (current_month - timedelta(days=1)).replace(day=1)
    next_month = (current_month + timedelta(days=32)).replace(day=1)

    youth_current = Youth.objects.filter(joined_at__gte=current_month.date()).count()
    youth_previous = Youth.objects.filter(joined_at__gte=previous_month.date(), joined_at__lt=current_month.date()).count()

    current_revenue = Payment.objects.filter(paid_at__gte=current_month).aggregate(total=Sum("amount"))["total"] or Decimal(0)
    previous_revenue = Payment.objects.filter(paid_at__gte=previous_month, paid_at__lt=current_month).aggregate(total=Sum("amount"))["total"] or Decimal(0)
    current_expenses = Transaction.objects.filter(
        transaction_type=Transaction.Type.EXPENSE,
        transaction_date__gte=current_month.date(),
        transaction_date__lt=next_month.date(),
    ).aggregate(total=Sum("amount"))["total"] or Decimal(0)

    recent_start = now - timedelta(days=attendance_days)
    previous_start = recent_start - timedelta(days=attendance_days)
    recent_records = Attendance.objects.filter(event__starts_at__gte=recent_start)
    previous_records = Attendance.objects.filter(event__starts_at__gte=previous_start, event__starts_at__lt=recent_start)

    def attendance_rate(queryset):
        eligible = queryset.exclude(status=Attendance.Status.EXCUSED)
        total = eligible.count()
        if not total:
            return 0.0
        present = eligible.filter(status__in=[Attendance.Status.PRESENT, Attendance.Status.CHECKED_IN, Attendance.Status.EARLY_DEPARTURE, Attendance.Status.LATE]).count()
        return round(present / total * 100, 2)

    youth_statuses = list(Youth.objects.values("status").annotate(count=Count("id")).order_by("status"))

    return {
        "total_youths": Youth.objects.exclude(status=Youth.Status.ARCHIVED).count(),
        "active_events": Event.objects.filter(status__in=[Event.Status.SCHEDULED, Event.Status.RESCHEDULED, Event.Status.IN_PROGRESS]).count(),
        "attendance_records": Attendance.objects.count(),
        "attendance_rate": attendance_rate(recent_records),
        "total_revenue": current_revenue,
        "monthly_net_profit": current_revenue - current_expenses,
        "total_expenses": Transaction.objects.filter(transaction_type=Transaction.Type.EXPENSE).aggregate(total=Sum("amount"))["total"] or Decimal(0),
        "total_branches": Branch.objects.filter(is_active=True).count(),
        "total_departments": Department.objects.filter(is_active=True).count(),
        "youth_statuses": youth_statuses,
        "youth_growth_percent": percent_change(youth_current, youth_previous),
        "revenue_growth_percent": percent_change(float(current_revenue), float(previous_revenue)),
        "attendance_change_percent": round(attendance_rate(recent_records) - attendance_rate(previous_records), 2),
        "youth_growth": youth_growth(months),
        "attendance_trends": attendance_trends(attendance_days),
        "revenue_trends": revenue_trends(months),
        "event_participation": event_participation(),
        "branch_comparison": branch_comparison(),
        "recent_activity": recent_activity(),
        "system_alerts": system_alerts(),
        "daily_bible_verse": DailyBibleVerseService.get_today(),
    }


def youth_growth(months=6):
    start = (timezone.now().replace(day=1) - timedelta(days=months * 31)).date()
    rows = Youth.objects.filter(joined_at__gte=start).annotate(month=TruncMonth("joined_at")).values("month").annotate(count=Count("id")).order_by("month")
    return [{"month": row["month"].strftime("%b %Y"), "count": row["count"]} for row in rows if row["month"]]


def attendance_trends(days=30):
    start = timezone.now() - timedelta(days=days)
    rows = Attendance.objects.filter(checked_in_at__gte=start).annotate(day=TruncDay("checked_in_at")).values("day").annotate(
        present=Count("id", filter=None),
    ).order_by("day")
    result = []
    present_statuses = [Attendance.Status.PRESENT, Attendance.Status.CHECKED_IN, Attendance.Status.EARLY_DEPARTURE, Attendance.Status.LATE]
    for row in rows:
        if not row["day"]:
            continue
        day = row["day"]
        records = Attendance.objects.filter(checked_in_at__date=day.date())
        present = records.filter(status__in=present_statuses).count()
        absent = records.filter(status__in=[Attendance.Status.ABSENT, Attendance.Status.PENDING_CHECK_IN]).count()
        total = present + absent
        result.append({"date": day.strftime("%Y-%m-%d"), "present": present, "absent": absent, "rate": round(present / total * 100, 2) if total else 0})
    return result


def revenue_trends(months=12):
    start = timezone.now().replace(day=1) - timedelta(days=months * 31)
    rows = Payment.objects.filter(paid_at__gte=start).annotate(month=TruncMonth("paid_at")).values("month").annotate(total=Sum("amount")).order_by("month")
    return [{"month": row["month"].strftime("%b %Y"), "total": float(row["total"] or 0)} for row in rows if row["month"]]


def event_participation():
    return list(Event.objects.values("event_type").annotate(count=Count("attendance_records", distinct=True)).order_by("event_type"))


def branch_comparison():
    result = []
    for branch in Branch.objects.filter(is_active=True):
        youth_count = branch.youths.count()
        revenue = Payment.objects.filter(pledge__branch=branch).aggregate(total=Sum("amount"))["total"] or Decimal(0)
        event_count = branch.events.count()
        result.append({"branch": branch.name, "youth_count": youth_count, "revenue": float(revenue), "event_count": event_count})
    return result


def recent_activity(limit=10):
    items = []
    for youth in Youth.objects.select_related("user").order_by("-id")[:limit]:
        items.append({"id": f"youth-{youth.id}", "type": "youth", "message": f"{youth} was registered", "timestamp": youth.user.date_joined})
    for payment in Payment.objects.select_related("pledge__user").order_by("-paid_at")[:limit]:
        items.append({"id": f"payment-{payment.id}", "type": "payment", "message": f"Payment of ₦{payment.amount:,.2f} recorded", "timestamp": payment.paid_at})
    for event in Event.objects.order_by("-id")[:limit]:
        items.append({"id": f"event-{event.id}", "type": "event", "message": f"Event {event.title} was updated", "timestamp": event.starts_at})
    for attendance in Attendance.objects.select_related("event", "user").order_by("-pk")[:limit]:
        participant = attendance.user.get_full_name() or attendance.user.username
        timestamp = attendance.checked_in_at or attendance.event.starts_at
        items.append({"id": f"attendance-{attendance.id}", "type": "attendance", "message": f"{participant} marked {attendance.get_status_display()} for {attendance.event.title}", "timestamp": timestamp})
    return sorted(items, key=lambda item: item["timestamp"] or timezone.now(), reverse=True)[:limit]


def system_alerts():
    alerts = []
    low_attendance = Event.objects.annotate(attendees=Count("attendance_records")).filter(attendees__lt=10).order_by("-starts_at")[:5]
    for event in low_attendance:
        alerts.append({"id": f"event-{event.id}", "severity": "warning", "title": "Low attendance", "message": f"{event.title} has {event.attendees} attendance records", "timestamp": event.starts_at, "acknowledged": False})
    overdue = Pledge.objects.filter(status=Pledge.Status.OVERDUE).count()
    if overdue:
        alerts.append({"id": "overdue-pledges", "severity": "error", "title": "Overdue pledges", "message": f"{overdue} pledges require attention", "timestamp": timezone.now(), "acknowledged": False})
    return alerts
