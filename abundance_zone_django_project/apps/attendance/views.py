import csv

from django.contrib import messages
from django.contrib.admin.models import ADDITION, CHANGE, DELETION, LogEntry
from django.contrib.auth import get_user_model
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views import View
from django.views.generic import ListView

from apps.accounts.decorators import effective_role
from apps.branches.models import Branch
from apps.events.models import Event
from apps.youths.models import Youth

from .forms import AttendanceRecordForm
from .models import Attendance
from .queries import ALL_BRANCHES, ATTENDED_STATUSES, attendance_branch_breakdown, attendance_queryset, attendance_summary, attendance_trend, available_events, branch_scope_options, eligible_youth

User = get_user_model()


class SuperAdminAttendanceMixin(LoginRequiredMixin, UserPassesTestMixin):
	login_url = "accounts:login"

	def test_func(self):
		return effective_role(self.request.user) == "SUPER_ADMIN"

	def handle_no_permission(self):
		if self.request.user.is_authenticated:
			raise PermissionDenied("Super Administrator access is required for attendance management.")
		return super().handle_no_permission()


class AttendanceDashboardView(SuperAdminAttendanceMixin, ListView):
	template_name = "attendance/dashboard.html"
	context_object_name = "attendance_records"
	paginate_by = 25

	def get_template_names(self):
		if getattr(self.request, "htmx", False):
			return ["attendance/partials/dashboard_content.html"]
		return [self.template_name]

	def get_queryset(self):
		return attendance_queryset(self.request.GET)

	def get_context_data(self, **kwargs):
		context = super().get_context_data(**kwargs)
		metrics_queryset = attendance_queryset(self.request.GET, include_status=False)
		context.update({
			"page_title": "Attendance Management",
			"page_eyebrow": "Participation and check-ins",
			"page_description": "Review attendance across all events and branches.",
			"filters": {key: self.request.GET.get(key, "") for key in ("q", "event", "branch", "status", "from", "to", "sort")},
			"statuses": Attendance.Status.choices,
			"branches": Branch.objects.filter(is_active=True).order_by("name"),
			"events": Event.objects.select_related("branch").order_by("-starts_at", "title"),
			"summary": attendance_summary(metrics_queryset),
			"trend": attendance_trend(metrics_queryset),
			"branch_breakdown": attendance_branch_breakdown(metrics_queryset),
			"admin_attendance_url": "/admin/attendance/attendance/",
			"create_attendance_url": reverse_lazy("accounts:attendance_create"),
			"export_url": f"/attendance/export.csv?{self.request.GET.urlencode()}",
		})
		return context


class AttendanceRecordFormView(SuperAdminAttendanceMixin, View):
	template_name = "attendance/record_form.html"

	def get_record(self, pk):
		if pk is None:
			return None
		return get_object_or_404(Attendance.objects.select_related("event", "user"), pk=pk)

	def get(self, request, pk=None):
		record = self.get_record(pk)
		form = AttendanceRecordForm(
			instance=record,
			branch_scope=request.GET.get("branch"),
			selected_event_id=request.GET.get("event") or (record.event_id if record else None),
		)
		return self.render_form(request, form, record)

	def post(self, request, pk=None):
		record = self.get_record(pk)
		selected_user_ids = list(dict.fromkeys(request.POST.getlist("bulk_user")))

		if selected_user_ids:
			branch_scope = request.POST.get("branch", ALL_BRANCHES)
			event_id = request.POST.get("event", "")
			event = get_object_or_404(Event.objects.select_related("branch"), pk=event_id) if event_id.isdigit() else None
			if not event or event.status in (Event.Status.CANCELLED, Event.Status.ARCHIVED):
				messages.error(request, "Choose an active event before saving bulk attendance.")
				return redirect("accounts:attendance_create")
			if not available_events(branch_scope).filter(pk=event.pk).exists():
				messages.error(request, "The selected event is outside the chosen branch scope.")
				return redirect(f"{reverse_lazy('accounts:attendance_create')}?branch={branch_scope}&event={event.pk}")

			method = request.POST.get("method", "manual").strip() or "manual"
			checked_in_at = self._parse_optional_datetime(request.POST.get("checked_in_at"))
			checked_out_at = self._parse_optional_datetime(request.POST.get("checked_out_at"))
			if checked_out_at and not checked_in_at:
				messages.error(request, "A check-out time requires a shared check-in time.")
				return redirect(f"{reverse_lazy('accounts:attendance_create')}?branch={branch_scope}&event={event.pk}")
			if checked_in_at and checked_out_at and checked_out_at < checked_in_at:
				messages.error(request, "Check-out must be later than check-in.")
				return redirect(f"{reverse_lazy('accounts:attendance_create')}?branch={branch_scope}&event={event.pk}")

			eligible = eligible_youth(branch_scope, event=event, exclude_attended=True)
			eligible_ids = set(eligible.values_list("user_id", flat=True))
			try:
				requested_ids = {int(user_id) for user_id in selected_user_ids}
			except (TypeError, ValueError):
				messages.error(request, "A selected youth record is invalid.")
				return redirect(f"{reverse_lazy('accounts:attendance_create')}?branch={branch_scope}&event={event.pk}")
			if requested_ids - eligible_ids:
				messages.error(request, "One or more selected youths are not eligible for this branch and event.")
				return redirect(f"{reverse_lazy('accounts:attendance_create')}?branch={branch_scope}&event={event.pk}")

			records = []
			with transaction.atomic():
				for user_id in requested_ids:
					status = request.POST.get(f"attendance_status_{user_id}", "").strip()
					if status not in Attendance.Status.values:
						messages.error(request, "Choose a valid attendance status for every selected youth.")
						return redirect(f"{reverse_lazy('accounts:attendance_create')}?branch={branch_scope}&event={event.pk}")
					attended = status in ATTENDED_STATUSES
					records.append(Attendance(
						event=event,
						user_id=user_id,
						status=status,
						checked_in_at=(checked_in_at or timezone.now()) if attended else None,
						checked_out_at=checked_out_at if attended else None,
						method=method,
						recorded_by=request.user,
					))
				Attendance.objects.bulk_create(records)
				LogEntry.objects.log_actions(
					user_id=request.user.pk,
					queryset=records,
					action_flag=ADDITION,
					change_message="Bulk attendance recorded through the Attendance Dashboard.",
				)
			messages.success(request, f"Recorded attendance for {len(records)} youth member(s).")
			return redirect("accounts:admin_attendance")

		record = self.get_record(pk)
		form = AttendanceRecordForm(
			request.POST,
			instance=record,
			branch_scope=request.POST.get("branch"),
			selected_event_id=request.POST.get("event"),
		)
		if not form.is_valid():
			return self.render_form(request, form, record)

		with transaction.atomic():
			attendance = form.save(commit=False)
			attendance.recorded_by = request.user
			attendance.save()
			LogEntry.objects.log_actions(
				user_id=request.user.pk,
				queryset=[attendance],
				action_flag=CHANGE if record else ADDITION,
				change_message="Updated through the Attendance Dashboard." if record else "Created through the Attendance Dashboard.",
				single_object=True,
			)

		messages.success(request, f"Attendance for {attendance.user.get_full_name() or attendance.user.username} was saved.")
		return redirect("accounts:admin_attendance")

	def _parse_optional_datetime(self, value):
		if not value:
			return None
		parsed = parse_datetime(value)
		if parsed and timezone.is_naive(parsed):
			return timezone.make_aware(parsed, timezone.get_current_timezone())
		return parsed

	def render_form(self, request, form, record=None):
		branch_scope = request.GET.get("branch") or request.POST.get("branch") or ALL_BRANCHES
		selected_event_id = request.GET.get("event") or request.POST.get("event") or (record.event_id if record else None)
		event = available_events(branch_scope).filter(pk=selected_event_id).first() if selected_event_id else None
		search = request.GET.get("q", "").strip()
		roster = eligible_youth(branch_scope, event=event, search=search, exclude_attended=True) if event else eligible_youth(branch_scope, search=search, exclude_attended=True)
		existing_individual_record = None
		if event:
			user_id = request.GET.get("user") or request.POST.get("user")
			if user_id:
				try:
					existing_individual_record = Attendance.objects.select_related("event", "user").filter(event=event, user_id=int(user_id)).first()
				except (TypeError, ValueError):
					pass
		existing_bulk_records = Attendance.objects.filter(event=event).select_related("event", "user") if event else Attendance.objects.none()
		context = {
			"form": form,
			"record": record,
			"branch_scope": branch_scope,
			"branch_options": branch_scope_options(),
			"available_events": available_events(branch_scope),
			"selected_event": event,
			"existing_individual_record": existing_individual_record,
			"existing_bulk_records": existing_bulk_records,
			"existing_bulk_count": existing_bulk_records.count(),
			"bulk_edit_url": f"/attendance/?event={event.pk}" if event else None,
			"roster": roster.order_by("branch__name", "user__first_name", "user__username")[:200],
			"search": search,
			"bulk_statuses": (
				(Attendance.Status.PRESENT, "Present"),
				(Attendance.Status.ABSENT, "Absent"),
				(Attendance.Status.EXCUSED, "Excused"),
			),
			"page_title": "Edit attendance" if record else "Record attendance",
			"page_eyebrow": "Attendance management",
			"page_description": "Record or correct a participant's status for an event.",
		}
		if getattr(request, "htmx", False):
			return render(request, "attendance/partials/record_scope.html", context)
		return render(request, self.template_name, context)


class AttendanceBulkRecordView(SuperAdminAttendanceMixin, View):
	template_name = "attendance/bulk_record.html"
	page_size = 100
	maximum_records = 500

	def get_event(self, event_id):
		if not event_id or not event_id.isdigit():
			return None
		return get_object_or_404(Event.objects.select_related("branch"), pk=event_id)

	def eligible_users(self, event, search=""):
		users = User.objects.filter(
			role="YOUTH_MEMBER",
			is_active=True,
			youth_profile__status=Youth.Status.ACTIVE,
		).select_related("branch", "youth_profile")
		if event is None:
			return users.none()
		if event.status in (Event.Status.CANCELLED, Event.Status.ARCHIVED):
			return users.none()
		if not event.is_regional:
			users = users.filter(youth_profile__branch_id=event.branch_id)
		if event.target_roles and "YOUTH_MEMBER" not in event.target_roles:
			return users.none()
		users = users.exclude(attendance_records__event=event)
		if search:
			users = users.filter(
				Q(username__icontains=search)
				| Q(first_name__icontains=search)
				| Q(last_name__icontains=search)
				| Q(email__icontains=search)
			)
		return users.order_by("first_name", "last_name", "username")

	def get_template_names(self):
		if getattr(self.request, "htmx", False):
			return ["attendance/partials/bulk_roster.html"]
		return [self.template_name]

	def get(self, request):
		event = self.get_event(request.GET.get("event", "").strip())
		search = request.GET.get("q", "").strip()
		candidates = self.eligible_users(event, search)
		from django.core.paginator import Paginator

		paginator = Paginator(candidates, self.page_size)
		page_obj = paginator.get_page(request.GET.get("page", 1))
		existing_records = Attendance.objects.filter(event=event).select_related("event", "user") if event else Attendance.objects.none()
		return render(request, self.get_template_names()[0], {
			"page_title": "Bulk record attendance",
			"page_eyebrow": "Attendance management",
			"page_description": "Record attendance for several eligible participants in one event.",
			"events": Event.objects.exclude(status__in=(Event.Status.CANCELLED, Event.Status.ARCHIVED)).select_related("branch").order_by("-starts_at", "title"),
			"event": event,
			"page_obj": page_obj,
			"filters": {"event": event.pk if event else "", "q": search},
			"statuses": Attendance.Status.choices,
			"can_submit": bool(event and event.status not in (Event.Status.CANCELLED, Event.Status.ARCHIVED)),
			"existing_attendance_count": existing_records.count(),
			"existing_attendance_records": existing_records.order_by("user__first_name", "user__username")[:10],
			"bulk_edit_url": f"/attendance/?event={event.pk}" if event else None,
		})

	def post(self, request):
		event = self.get_event(request.POST.get("event", "").strip())
		if not event or event.status in (Event.Status.CANCELLED, Event.Status.ARCHIVED):
			messages.error(request, "Choose an active event before recording attendance.")
			return redirect("accounts:attendance_bulk_record")
		fallback_status = request.POST.get("status", "").strip()
		user_ids = list(dict.fromkeys(request.POST.getlist("users")))
		if not user_ids:
			messages.warning(request, "Select at least one eligible youth member.")
			return redirect(f"{reverse_lazy('accounts:attendance_bulk_record')}?event={event.pk}")
		if len(user_ids) > self.maximum_records:
			messages.error(request, f"Record attendance in batches of {self.maximum_records} participants or fewer.")
			return redirect(f"{reverse_lazy('accounts:attendance_bulk_record')}?event={event.pk}")

		eligible_ids = set(self.eligible_users(event).filter(pk__in=user_ids).values_list("pk", flat=True))
		if eligible_ids != {int(user_id) for user_id in user_ids if user_id.isdigit()}:
			messages.error(request, "One or more selected participants are not eligible for this event or already have a record.")
			return redirect(f"{reverse_lazy('accounts:attendance_bulk_record')}?event={event.pk}")

		checked_in_at = self._parse_optional_datetime(request.POST.get("checked_in_at"))
		checked_out_at = self._parse_optional_datetime(request.POST.get("checked_out_at"))
		method = request.POST.get("method", "manual").strip() or "manual"
		if checked_out_at and not checked_in_at:
			messages.error(request, "A check-out time requires a shared check-in time.")
			return redirect(f"{reverse_lazy('accounts:attendance_bulk_record')}?event={event.pk}")
		if checked_in_at and checked_out_at and checked_out_at < checked_in_at:
			messages.error(request, "Check-out must be later than check-in.")
			return redirect(f"{reverse_lazy('accounts:attendance_bulk_record')}?event={event.pk}")
		with transaction.atomic():
			records = []
			for user_id in user_ids:
				status = request.POST.get(f"attendance_status_{user_id}", fallback_status).strip()
				if status not in Attendance.Status.values:
					messages.error(request, "Choose a valid attendance status for every selected youth.")
					return redirect(f"{reverse_lazy('accounts:attendance_bulk_record')}?event={event.pk}")
				attended = status in ATTENDED_STATUSES
				records.append(Attendance(
					event=event,
					user_id=user_id,
					status=status,
					checked_in_at=(checked_in_at or timezone.now()) if attended else None,
					checked_out_at=checked_out_at if attended else None,
					method=method,
					recorded_by=request.user,
				))
			Attendance.objects.bulk_create(records)
			LogEntry.objects.log_actions(
				user_id=request.user.pk,
				queryset=records,
				action_flag=ADDITION,
				change_message=f"Bulk recorded {len(records)} attendance record(s) through the Attendance Dashboard.",
			)
		messages.success(request, f"Recorded {len(records)} attendance record(s) for {event.title}.")
		return redirect("accounts:admin_attendance")


	def _parse_optional_datetime(self, value):
		if not value:
			return None
		parsed = parse_datetime(value)
		if parsed and timezone.is_naive(parsed):
			return timezone.make_aware(parsed, timezone.get_current_timezone())
		return parsed


class AttendanceDeleteView(SuperAdminAttendanceMixin, View):
	http_method_names = ["post"]

	def post(self, request, pk):
		with transaction.atomic():
			attendance = get_object_or_404(Attendance.objects.select_related("event", "user"), pk=pk)
			object_repr = str(attendance)
			LogEntry.objects.log_actions(
				user_id=request.user.pk,
				queryset=[attendance],
				action_flag=DELETION,
				change_message="Deleted through the Attendance Dashboard.",
				single_object=True,
			)
			attendance.delete()
		messages.success(request, f"Attendance record '{object_repr}' was deleted; the action is recorded in Admin history.")
		return redirect("accounts:admin_attendance")


class AttendanceBulkUpdateView(SuperAdminAttendanceMixin, View):
	http_method_names = ["post"]

	def post(self, request):
		record_ids = request.POST.getlist("records")
		status = request.POST.get("status", "").strip()
		if status not in Attendance.Status.values:
			messages.error(request, "Choose a valid attendance status.")
			return redirect("accounts:admin_attendance")
		if not record_ids:
			messages.warning(request, "Select at least one attendance record.")
			return redirect("accounts:admin_attendance")

		with transaction.atomic():
			records = list(Attendance.objects.filter(pk__in=record_ids).select_related("event", "user"))
			now = timezone.now()
			for record in records:
				record.status = status
				record.recorded_by = request.user
				record.method = "manual"
				if status in ATTENDED_STATUSES:
					record.checked_in_at = record.checked_in_at or now
				else:
					record.checked_in_at = None
					record.checked_out_at = None
				record.save(update_fields=("status", "recorded_by", "method", "checked_in_at", "checked_out_at"))
			if records:
				LogEntry.objects.log_actions(
					user_id=request.user.pk,
					queryset=records,
					action_flag=CHANGE,
					change_message=f"Bulk status set to {status} through the Attendance Dashboard.",
				)

		messages.success(request, f"Updated {len(records)} attendance record(s).")
		return redirect("accounts:admin_attendance")


class AttendanceExportView(SuperAdminAttendanceMixin, View):
	def get(self, request):
		response = HttpResponse(content_type="text/csv; charset=utf-8")
		response["Content-Disposition"] = 'attachment; filename="abundance-zone-attendance.csv"'
		response.write("\ufeff")
		writer = csv.writer(response)
		writer.writerow(("Event", "Event date", "Branch", "Username", "Email", "Role", "Status", "Checked in", "Checked out", "Method", "Recorded by"))
		for record in attendance_queryset(request.GET):
			writer.writerow(tuple(_csv_value(value) for value in (
				record.event.title,
				timezone.localtime(record.event.starts_at).strftime("%Y-%m-%d %H:%M"),
				record.event.branch.name if record.event.branch_id else "Regional",
				record.user.username,
				record.user.email,
				record.user.get_role_display(),
				record.get_status_display(),
				timezone.localtime(record.checked_in_at).strftime("%Y-%m-%d %H:%M") if record.checked_in_at else "",
				timezone.localtime(record.checked_out_at).strftime("%Y-%m-%d %H:%M") if record.checked_out_at else "",
				record.method,
				record.recorded_by.username,
			)))
		return response


def _csv_value(value):
	value = "" if value is None else str(value)
	return "'" + value if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value
