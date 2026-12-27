from datetime import timedelta

from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.utils import timezone
from django.utils.dateparse import parse_date

from apps.branches.models import Branch
from apps.events.models import Event
from apps.youths.models import Youth

from .models import Attendance


ATTENDED_STATUSES = (
    Attendance.Status.CHECKED_IN,
    Attendance.Status.PRESENT,
    Attendance.Status.EARLY_DEPARTURE,
    Attendance.Status.LATE,
)
EXCLUDED_FROM_RATE = (Attendance.Status.EXCUSED,)
DEFAULT_ORDERING = "-event__starts_at"
ALLOWED_ORDERING = {
    "event__starts_at",
    "-event__starts_at",
    "user__first_name",
    "-user__first_name",
    "status",
    "-status",
}
ALL_BRANCHES = "all"


def branch_scope_options():
    return [(ALL_BRANCHES, "All branches"), *Branch.objects.filter(is_active=True).order_by("name").values_list("pk", "name")]


def available_events(branch_scope=ALL_BRANCHES):
    events = Event.objects.exclude(status__in=(Event.Status.CANCELLED, Event.Status.ARCHIVED)).select_related("branch")
    if branch_scope == ALL_BRANCHES:
        return events.order_by("-starts_at", "title")
    if not str(branch_scope).isdigit():
        return events.none()
    return events.filter(Q(branch_id=int(branch_scope)) | Q(is_regional=True)).order_by("-starts_at", "title")


def eligible_youth(branch_scope=ALL_BRANCHES, event=None, search="", include_user_id=None, exclude_attended=False):
    youths = Youth.objects.select_related("user", "branch", "department")
    active_youth = Q(status=Youth.Status.ACTIVE, user__is_active=True, user__role="YOUTH_MEMBER")
    youths = youths.filter(active_youth | Q(user_id=include_user_id)) if include_user_id else youths.filter(active_youth)
    if branch_scope != ALL_BRANCHES:
        if not str(branch_scope).isdigit():
            return youths.none()
        youths = youths.filter(branch_id=int(branch_scope))
    if event:
        if event.status in (Event.Status.CANCELLED, Event.Status.ARCHIVED):
            return youths.none()
        if not available_events(branch_scope).filter(pk=event.pk).exists():
            return youths.none()
        if not event.is_regional:
            youths = youths.filter(branch_id=event.branch_id)
        if event.target_roles and "YOUTH_MEMBER" not in event.target_roles:
            return youths.none()
        if event.departments.exists():
            youths = youths.filter(department__in=event.departments.all())
        if exclude_attended:
            youths = youths.exclude(user__attendance_records__event=event)
    if search:
        youths = youths.filter(
            Q(user__username__icontains=search)
            | Q(user__first_name__icontains=search)
            | Q(user__last_name__icontains=search)
            | Q(user__email__icontains=search)
        )
    return youths.order_by("user__first_name", "user__last_name", "user__username")


def attendance_queryset(params, *, include_status=True):
    queryset = Attendance.objects.select_related(
        "event",
        "event__branch",
        "user",
        "user__branch",
        "recorded_by",
    )

    search = params.get("q", "").strip()
    if search:
        queryset = queryset.filter(
            Q(user__username__icontains=search)
            | Q(user__first_name__icontains=search)
            | Q(user__last_name__icontains=search)
            | Q(user__email__icontains=search)
            | Q(event__title__icontains=search)
            | Q(event__venue__icontains=search)
        )

    event_id = params.get("event", "").strip()
    if event_id:
        if event_id.isdigit():
            queryset = queryset.filter(event_id=int(event_id))
        else:
            queryset = queryset.none()

    branch_id = params.get("branch", "").strip()
    if branch_id == "regional":
        queryset = queryset.filter(event__is_regional=True)
    elif branch_id:
        if branch_id.isdigit():
            queryset = queryset.filter(event__branch_id=int(branch_id))
        else:
            queryset = queryset.none()

    if include_status:
        status = params.get("status", "").strip()
        if status:
            if status in Attendance.Status.values:
                queryset = queryset.filter(status=status)
            else:
                queryset = queryset.none()

    start = parse_date(params.get("from", "").strip())
    end = parse_date(params.get("to", "").strip())
    if start:
        queryset = queryset.filter(event__starts_at__date__gte=start)
    if end:
        queryset = queryset.filter(event__starts_at__date__lte=end)

    ordering = params.get("sort", DEFAULT_ORDERING).strip()
    if ordering not in ALLOWED_ORDERING:
        ordering = DEFAULT_ORDERING
    return queryset.order_by(ordering, "pk")


def attendance_summary(queryset):
    counts = queryset.aggregate(
        total=Count("pk"),
        attended=Count("pk", filter=Q(status__in=ATTENDED_STATUSES)),
        absent=Count("pk", filter=Q(status=Attendance.Status.ABSENT)),
        excused=Count("pk", filter=Q(status=Attendance.Status.EXCUSED)),
        pending=Count("pk", filter=Q(status=Attendance.Status.PENDING_CHECK_IN)),
        late=Count("pk", filter=Q(status=Attendance.Status.LATE)),
    )
    eligible = counts["total"] - counts["excused"]
    counts["eligible"] = eligible
    counts["attendance_rate"] = round(counts["attended"] / eligible * 100, 1) if eligible else 0.0
    return counts


def attendance_trend(queryset, *, days=30):
    end = timezone.localdate()
    start = end - timedelta(days=days - 1)
    rows = (
        queryset.filter(event__starts_at__date__gte=start, event__starts_at__date__lte=end)
        .annotate(day=TruncDate("event__starts_at"))
        .values("day")
        .annotate(
            attended=Count("pk", filter=Q(status__in=ATTENDED_STATUSES)),
            eligible=Count("pk", filter=~Q(status__in=EXCLUDED_FROM_RATE)),
        )
        .order_by("day")
    )
    by_day = {row["day"]: row for row in rows}
    trend = []
    for offset in range(days):
        day = start + timedelta(days=offset)
        row = by_day.get(day, {})
        eligible = row.get("eligible", 0)
        attended = row.get("attended", 0)
        trend.append({
            "date": day.isoformat(),
            "attended": attended,
            "eligible": eligible,
            "rate": round(attended / eligible * 100, 1) if eligible else 0.0,
        })
    return trend


def attendance_branch_breakdown(queryset, *, limit=10):
    rows = (
        queryset.order_by()
        .values("event__branch_id", "event__branch__name")
        .annotate(
            total=Count("pk"),
            attended=Count("pk", filter=Q(status__in=ATTENDED_STATUSES)),
            eligible=Count("pk", filter=~Q(status__in=EXCLUDED_FROM_RATE)),
        )
        .order_by("event__branch__name")[:limit]
    )
    return [
        {
            "branch": row["event__branch__name"] or "Regional",
            "total": row["total"],
            "attended": row["attended"],
            "eligible": row["eligible"],
            "rate": round(row["attended"] / row["eligible"] * 100, 1) if row["eligible"] else 0.0,
        }
        for row in rows
    ]