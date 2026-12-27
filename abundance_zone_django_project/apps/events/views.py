import calendar
from datetime import date, datetime, time, timedelta

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from apps.accounts.decorators import effective_role
from apps.attendance.models import Attendance
from apps.branches.models import Branch
from apps.youths.models import Youth

from .forms import EventForm
from .models import Event, RSVP


class EventRoleMixin(LoginRequiredMixin, UserPassesTestMixin):
    login_url = "accounts:login"
    allowed_roles = ("SUPER_ADMIN", "BRANCH_COORDINATOR", "DEPARTMENT_LEADER", "YOUTH_MEMBER")
    write_roles = ("SUPER_ADMIN", "BRANCH_COORDINATOR", "DEPARTMENT_LEADER")

    def test_func(self):
        return effective_role(self.request.user) in self.allowed_roles

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            raise PermissionDenied("You do not have permission to access events.")
        return super().handle_no_permission()

    def scope_queryset(self, queryset, write=False):
        role = effective_role(self.request.user)
        if write and role not in self.write_roles:
            raise PermissionDenied("You do not have permission to change events.")
        if role == "SUPER_ADMIN" or self.request.user.is_superuser:
            return queryset
        if role == "BRANCH_COORDINATOR":
            branch_id = self.request.user.coordinated_branches.values_list("id", flat=True).first()
            return queryset.filter(branch_id=branch_id) if branch_id else queryset.none()
        if role == "DEPARTMENT_LEADER":
            branch_id = self.request.user.led_departments.values_list("branch_id", flat=True).first()
            return queryset.filter(branch_id=branch_id) if branch_id else queryset.none()
        return queryset.filter(status__in=[Event.Status.SCHEDULED, Event.Status.RESCHEDULED, Event.Status.IN_PROGRESS, Event.Status.COMPLETED])


class EventQuerysetMixin(EventRoleMixin):
    model = Event

    def get_queryset(self):
        queryset = self.scope_queryset(
            Event.objects.select_related("branch", "created_by").annotate(rsvp_total=Count("rsvps", distinct=True), attendance_total=Count("attendance_records", distinct=True))
        ).order_by("-starts_at", "pk")
        params = self.request.GET
        query = params.get("q", "").strip()
        if query:
            queryset = queryset.filter(Q(title__icontains=query) | Q(description__icontains=query) | Q(venue__icontains=query) | Q(branch__name__icontains=query))
        for param, field in (("status", "status"), ("event_type", "event_type")):
            value = params.get(param, "").strip()
            if value:
                queryset = queryset.filter(**{field: value})
        branch_value = params.get("branch", "").strip()
        if branch_value == "regional":
            queryset = queryset.filter(is_regional=True)
        elif branch_value:
            queryset = queryset.filter(branch_id=branch_value)
        start = params.get("from", "").strip()
        end = params.get("to", "").strip()
        if start:
            parsed_start = parse_date(start)
            if parsed_start:
                queryset = queryset.filter(starts_at__date__gte=parsed_start)
        if end:
            parsed_end = parse_date(end)
            if parsed_end:
                queryset = queryset.filter(starts_at__date__lte=parsed_end)
        if self.request.user.role == self.request.user.Role.YOUTH_MEMBER:
            profile = getattr(self.request.user, "youth_profile", None)
            if profile:
                queryset = queryset.filter(Q(is_regional=True) | Q(branch_id=profile.branch_id))
            else:
                queryset = queryset.none()
            queryset = queryset.filter(is_active=True)
            queryset = queryset.filter(Q(target_roles=[]) | Q(target_roles__icontains=self.request.user.role))
        return queryset


class EventListView(EventQuerysetMixin, ListView):
    template_name = "events/list.html"
    context_object_name = "events"
    paginate_by = 12

    def get_template_names(self):
        return ["events/partials/results.html"] if getattr(self.request, "htmx", False) else [self.template_name]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        scoped = self.scope_queryset(Event.objects.all())
        context.update({
            "page_title": "Events",
            "page_eyebrow": "Programmes and gatherings",
            "page_description": "Plan events, manage RSVPs, and connect attendance across the network.",
            "branches": Branch.objects.filter(is_active=True).order_by("name"),
            "event_types": Event.EventType.choices,
            "statuses": Event.Status.choices,
            "filters": {key: self.request.GET.get(key, "") for key in ("q", "status", "event_type", "branch", "from", "to")},
            "total_events": scoped.count(),
            "upcoming_events": scoped.filter(starts_at__gte=timezone.now()).exclude(status__in=[Event.Status.CANCELLED, Event.Status.ARCHIVED]).count(),
            "draft_events": scoped.filter(status=Event.Status.DRAFT).count(),
            "regional_events": scoped.filter(is_regional=True).count(),
            "can_manage_events": effective_role(self.request.user) in self.write_roles or self.request.user.is_superuser,
            "admin_events_url": "/admin/events/event/",
        })
        return context


class EventCalendarView(EventRoleMixin, View):
    def get_template_names(self):
        if getattr(self.request, "htmx", False):
            return ["events/partials/calendar_dashboard.html"]
        return ["events/calendar.html"]

    def get(self, request):
        today = timezone.localdate()
        try:
            year = int(request.GET.get("year", today.year))
            month = int(request.GET.get("month", today.month))
            if not 1900 <= year <= 2200:
                year = today.year
        except (TypeError, ValueError):
            year, month = today.year, today.month
        month = min(max(month, 1), 12)
        first = date(year, month, 1)
        next_month = date(year + (month == 12), month % 12 + 1, 1)
        month_start = timezone.make_aware(datetime.combine(first, time.min))
        month_end = timezone.make_aware(datetime.combine(next_month, time.min))
        present_statuses = (Attendance.Status.PRESENT, Attendance.Status.CHECKED_IN, Attendance.Status.EARLY_DEPARTURE, Attendance.Status.LATE)
        queryset = self.scope_queryset(Event.objects.select_related("branch").annotate(
            rsvp_total=Count("rsvps", distinct=True),
            attending_rsvp_total=Count("rsvps", filter=Q(rsvps__status=RSVP.Status.ATTENDING), distinct=True),
            attendance_total=Count("attendance_records", distinct=True),
            checked_in_total=Count("attendance_records", filter=Q(attendance_records__status__in=present_statuses), distinct=True),
        )).filter(starts_at__gte=month_start, starts_at__lt=month_end)
        events = list(queryset.order_by("starts_at", "pk"))
        by_day = {}
        for event in events:
            by_day.setdefault(timezone.localtime(event.starts_at).day, []).append(event)
        weeks = [
            [{"day": day_number, "events": by_day.get(day_number, []), "is_today": day_number == today.day and month == today.month and year == today.year} if day_number else {"day": None, "events": [], "is_today": False} for day_number in week]
            for week in calendar.Calendar(firstweekday=0).monthdayscalendar(year, month)
        ]
        role = effective_role(request.user)
        now = timezone.now()
        previous_month = first - timedelta(days=1)
        previous_url = f"?year={previous_month.year}&month={previous_month.month}"
        next_url = f"?year={next_month.year}&month={next_month.month}"
        today_url = f"?year={today.year}&month={today.month}"
        can_manage_events = role in self.write_roles or request.user.is_superuser
        context = {
            "page_title": "Event calendar",
            "page_eyebrow": "Programmes and gatherings",
            "page_description": "Plan events, review registrations, and manage attendance across the network.",
            "month_label": first.strftime("%B %Y"),
            "weekday_names": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
            "calendar_weeks": weeks,
            "month_events": events,
            "event_count": len(events),
            "upcoming_count": sum(event.starts_at >= now and event.status not in (Event.Status.CANCELLED, Event.Status.ARCHIVED) for event in events),
            "rsvp_count": sum(event.attending_rsvp_total for event in events),
            "checked_in_count": sum(event.checked_in_total for event in events),
            "can_manage_events": can_manage_events,
            "can_create_event": can_manage_events and (year, month) >= (today.year, today.month),
            "admin_events_url": "/admin/events/event/",
            "year": year,
            "month": month,
            "year_options": sorted(set(range(max(1900, today.year - 10), min(2200, today.year + 11))) | {year}),
            "previous_month": previous_month,
            "next_month": next_month,
            "previous_url": previous_url,
            "next_url": next_url,
            "today_url": today_url,
            "today": today,
        }
        return render(request, self.get_template_names()[0], context)


class EventCreateView(EventRoleMixin, CreateView):
    model = Event
    form_class = EventForm
    template_name = "events/form.html"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and effective_role(request.user) not in self.write_roles and not request.user.is_superuser:
            raise PermissionDenied("You cannot create events.")
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["request_user"] = self.request.user
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({"page_title": "Create event", "page_eyebrow": "Events", "page_description": "Schedule a branch or regional event."})
        return context

    def form_valid(self, form):
        if effective_role(self.request.user) == "BRANCH_COORDINATOR":
            branch = self.request.user.coordinated_branches.first()
            if not branch or form.cleaned_data.get("branch") != branch or form.cleaned_data.get("is_regional"):
                form.add_error("branch", "Coordinators may only create events for their assigned branch.")
                return self.form_invalid(form)
        if effective_role(self.request.user) == "DEPARTMENT_LEADER":
            department = self.request.user.led_departments.select_related("branch").first()
            if not department or form.cleaned_data.get("branch") != department.branch or form.cleaned_data.get("is_regional"):
                form.add_error("branch", "Department leaders may only create events for their department branch.")
                return self.form_invalid(form)
            if list(form.cleaned_data.get("departments", [])) != [department]:
                form.add_error("departments", "Department leaders may only target their assigned department.")
                return self.form_invalid(form)
        response = super().form_valid(form)
        messages.success(self.request, f"Event ‘{self.object.title}’ created.")
        return response

    def get_success_url(self):
        return reverse_lazy("events:detail", kwargs={"pk": self.object.pk})


class EventDetailView(EventQuerysetMixin, DetailView):
    template_name = "events/detail.html"
    context_object_name = "event"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        event = self.object
        current_rsvp = event.rsvps.filter(user=self.request.user).first()
        context.update({
            "page_title": event.title,
            "page_eyebrow": "Event details",
            "rsvps": event.rsvps.select_related("user").order_by("status", "user__first_name"),
            "going_count": event.rsvps.filter(status=RSVP.Status.ATTENDING).count(),
            "current_rsvp": current_rsvp,
            "attendance_records": event.attendance_records.select_related("user", "recorded_by").order_by("-checked_in_at")[:30],
            "can_manage_events": effective_role(self.request.user) in self.write_roles or self.request.user.is_superuser,
            "admin_event_url": f"/admin/events/event/{event.pk}/change/",
        })
        return context


class EventUpdateView(EventQuerysetMixin, UpdateView):
    form_class = EventForm
    template_name = "events/form.html"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and effective_role(request.user) not in self.write_roles and not request.user.is_superuser:
            raise PermissionDenied("You cannot edit events.")
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["request_user"] = self.request.user
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({"page_title": f"Edit {self.object.title}", "page_eyebrow": "Events", "page_description": "Update event details and lifecycle status."})
        return context

    def form_valid(self, form):
        role = effective_role(self.request.user)
        if role == "BRANCH_COORDINATOR":
            branch = self.request.user.coordinated_branches.first()
            if not branch or form.cleaned_data.get("branch") != branch or form.cleaned_data.get("is_regional"):
                form.add_error("branch", "Coordinators may only manage events for their assigned branch.")
                return self.form_invalid(form)
        if role == "DEPARTMENT_LEADER":
            department = self.request.user.led_departments.select_related("branch").first()
            if not department or form.cleaned_data.get("branch") != department.branch or form.cleaned_data.get("is_regional"):
                form.add_error("branch", "Department leaders may only manage events for their department branch.")
                return self.form_invalid(form)
            if list(form.cleaned_data.get("departments", [])) != [department]:
                form.add_error("departments", "Department leaders may only target their assigned department.")
                return self.form_invalid(form)
        response = super().form_valid(form)
        messages.success(self.request, f"Event ‘{self.object.title}’ updated.")
        return response

    def get_success_url(self):
        return reverse_lazy("events:detail", kwargs={"pk": self.object.pk})


class EventCancelView(EventRoleMixin, View):
    http_method_names = ["post"]

    def post(self, request, pk):
        if effective_role(request.user) not in self.write_roles and not request.user.is_superuser:
            raise PermissionDenied("You cannot cancel events.")
        event = get_object_or_404(Event.objects.all(), pk=pk)
        self._check_branch_scope(event)
        event.status = Event.Status.CANCELLED
        event.save(update_fields=["status", "updated_at"])
        messages.success(request, f"Event ‘{event.title}’ was cancelled; its history is retained.")
        return redirect("events:detail", pk=event.pk)

    def _check_branch_scope(self, event):
        role = effective_role(self.request.user)
        if role == "BRANCH_COORDINATOR" and event.branch_id != self.request.user.coordinated_branches.values_list("id", flat=True).first():
            raise PermissionDenied("This event is outside your branch.")
        if role == "DEPARTMENT_LEADER" and event.branch_id != self.request.user.led_departments.values_list("branch_id", flat=True).first():
            raise PermissionDenied("This event is outside your department.")


class RSVPView(EventRoleMixin, View):
    http_method_names = ["post"]

    def post(self, request, pk):
        if effective_role(request.user) not in ("YOUTH_MEMBER", "SUPER_ADMIN") and not request.user.is_superuser:
            raise PermissionDenied("Only youth members and Super Admins can update an RSVP.")
        event = get_object_or_404(Event.objects.all(), pk=pk)
        status = request.POST.get("status", "").upper()
        if status not in RSVP.Status.values:
            return HttpResponse("Choose a valid RSVP status.", status=400)
        if event.status not in (Event.Status.SCHEDULED, Event.Status.RESCHEDULED):
            return HttpResponse("This event is not accepting RSVPs.", status=400)
        if request.user.role == request.user.Role.YOUTH_MEMBER:
            profile = getattr(request.user, "youth_profile", None)
            if not profile:
                raise PermissionDenied("Your youth profile is required to RSVP.")
            if not event.is_regional and profile.branch_id != event.branch_id:
                raise PermissionDenied("You can only RSVP to events for your branch.")
            if event.target_roles and request.user.role not in event.target_roles:
                raise PermissionDenied("This event is not targeted to your role.")
        if status == RSVP.Status.ATTENDING and event.capacity:
            existing_going = event.rsvps.filter(status=RSVP.Status.ATTENDING).count()
            already_going = event.rsvps.filter(user=request.user, status=RSVP.Status.ATTENDING).exists()
            if existing_going >= event.capacity and not already_going:
                return HttpResponse("This event has reached its RSVP capacity.", status=409)
        RSVP.objects.update_or_create(event=event, user=request.user, defaults={"status": status})
        messages.success(request, "Your RSVP was saved.")
        return redirect("events:detail", pk=event.pk)


class EventAttendanceView(EventRoleMixin, View):
    template_name = "events/attendance.html"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and effective_role(request.user) not in ("SUPER_ADMIN", "BRANCH_COORDINATOR", "DEPARTMENT_LEADER") and not request.user.is_superuser:
            raise PermissionDenied("You cannot manage attendance.")
        return super().dispatch(request, *args, **kwargs)

    def get(self, request, pk):
        event = get_object_or_404(Event.objects.all(), pk=pk)
        self._check_scope(event)
        confirmed_rsvps = event.rsvps.filter(status=RSVP.Status.ATTENDING).select_related("user", "user__branch")
        attendee_rows = {
            rsvp.user_id: {"user": rsvp.user, "user_id": rsvp.user_id, "rsvp_status": rsvp.get_status_display()}
            for rsvp in confirmed_rsvps
        }
        existing_records = Attendance.objects.filter(event=event).select_related("user", "user__branch")
        for record in existing_records:
            attendee_rows.setdefault(record.user_id, {
                "user": record.user,
                "user_id": record.user_id,
                "rsvp_status": "",
            })["attendance_record"] = record
        present_statuses = {Attendance.Status.PRESENT, Attendance.Status.CHECKED_IN, Attendance.Status.EARLY_DEPARTURE, Attendance.Status.LATE}
        for attendee in attendee_rows.values():
            attendee.setdefault("attendance_record", None)
            attendee["attendance_status"] = attendee["attendance_record"].status if attendee["attendance_record"] else Attendance.Status.PENDING_CHECK_IN
        attendees = sorted(
            attendee_rows.values(),
            key=lambda row: (not bool(row["rsvp_status"]), row["user"].first_name.casefold(), row["user"].last_name.casefold(), row["user"].username.casefold()),
        )
        present_count = sum(attendee["attendance_status"] in present_statuses for attendee in attendees)
        absent_count = sum(attendee["attendance_status"] == Attendance.Status.ABSENT for attendee in attendees)
        pending_count = sum(attendee["attendance_status"] == Attendance.Status.PENDING_CHECK_IN for attendee in attendees)
        return render(request, self.template_name, {
            "event": event,
            "attendees": attendees,
            "attendance_statuses": Attendance.Status.choices,
            "rsvp_count": confirmed_rsvps.count(),
            "attendee_count": len(attendees),
            "present_count": present_count,
            "absent_count": absent_count,
            "pending_count": pending_count,
            "page_title": f"Attendance · {event.title}",
            "page_eyebrow": "Event attendance",
        })

    def post(self, request, pk):
        event = get_object_or_404(Event.objects.all(), pk=pk)
        self._check_scope(event)
        rsvp_users = set(event.rsvps.filter(status=RSVP.Status.ATTENDING).values_list("user_id", flat=True))
        recorded_users = set(Attendance.objects.filter(event=event).values_list("user_id", flat=True))
        allowed_users = rsvp_users | recorded_users
        youth_ids = request.POST.getlist("present_user")
        present_users = set(youth_ids) & {str(user_id) for user_id in allowed_users}
        existing_records = {
            record.user_id: record
            for record in Attendance.objects.filter(event=event, user_id__in=allowed_users)
        }
        attendance_statuses = {}
        for user_id in allowed_users:
            raw_status = request.POST.get(f"attendance_status_{user_id}")
            if raw_status is None:
                attendance_statuses[user_id] = Attendance.Status.PRESENT if str(user_id) in present_users else Attendance.Status.ABSENT
            elif raw_status in Attendance.Status.values:
                attendance_statuses[user_id] = raw_status
            else:
                return HttpResponse("Choose a valid attendance status.", status=400)
        recorded = 0
        with transaction.atomic():
            for user_id in allowed_users:
                status = attendance_statuses[user_id]
                existing_record = existing_records.get(user_id)
                checked_in = status in (Attendance.Status.PRESENT, Attendance.Status.CHECKED_IN, Attendance.Status.EARLY_DEPARTURE, Attendance.Status.LATE)
                Attendance.objects.update_or_create(
                    event=event,
                    user_id=user_id,
                    defaults={
                        "status": status,
                        "checked_in_at": (existing_record.checked_in_at if existing_record and existing_record.checked_in_at else timezone.now()) if checked_in else None,
                        "checked_out_at": existing_record.checked_out_at if existing_record else None,
                        "method": "manual",
                        "recorded_by": request.user,
                    },
                )
                recorded += 1
        messages.success(request, f"Attendance saved for {recorded} RSVP attendee(s).")
        return redirect("events:attendance", pk=event.pk)

    def _check_scope(self, event):
        role = effective_role(self.request.user)
        if role == "BRANCH_COORDINATOR" and event.branch_id != self.request.user.coordinated_branches.values_list("id", flat=True).first():
            raise PermissionDenied("This event is outside your branch.")
        if role == "DEPARTMENT_LEADER" and event.branch_id != self.request.user.led_departments.values_list("branch_id", flat=True).first():
            raise PermissionDenied("This event is outside your department.")
