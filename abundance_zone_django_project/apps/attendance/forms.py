from django import forms
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError

from apps.events.models import Event
from apps.youths.models import Youth

from .models import Attendance
from .queries import ALL_BRANCHES, ATTENDED_STATUSES, available_events, branch_scope_options, eligible_youth


User = get_user_model()


class AttendanceRecordForm(forms.ModelForm):
    checked_in_at = forms.DateTimeField(
        required=False,
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S%z"],
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
    )
    checked_out_at = forms.DateTimeField(
        required=False,
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S%z"],
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
    )

    class Meta:
        model = Attendance
        fields = ("event", "user", "status", "checked_in_at", "checked_out_at", "method")
        widgets = {
            "checked_in_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
            "checked_out_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
        }

    def __init__(self, *args, **kwargs):
        branch_scope = kwargs.pop("branch_scope", None)
        selected_event_id = kwargs.pop("selected_event_id", None)
        super().__init__(*args, **kwargs)
        event_id = selected_event_id or (self.data.get("event") if self.is_bound else self.instance.event_id)
        if branch_scope is None:
            branch_scope = self.data.get("branch") if self.is_bound else self.initial.get("branch")
        if not branch_scope and event_id:
            selected = Event.objects.filter(pk=event_id).only("branch_id", "is_regional").first()
            selected_branch_id = getattr(selected, "branch_id", None) if selected else None
            if selected_branch_id:
                branch_scope = str(selected_branch_id)
        branch_scope = branch_scope or ALL_BRANCHES
        self.branch_scope = str(branch_scope)
        self.fields["branch"] = forms.ChoiceField(
            choices=branch_scope_options(),
            initial=self.branch_scope,
            required=False,
            label="Branch scope",
        )
        events = available_events(self.branch_scope)
        if self.instance.pk:
            events = events | Event.objects.filter(pk=self.instance.event_id)
        self.fields["event"] = forms.ModelChoiceField(
            queryset=events,
            empty_label="Select an event",
            initial=event_id,
            label="Event",
        )
        self.selected_event = events.filter(pk=event_id).first() if event_id else None
        participants = eligible_youth(
            self.branch_scope,
            event=self.selected_event,
            include_user_id=self.instance.user_id if self.instance.pk else None,
        )
        participant_users = User.objects.filter(pk__in=participants.values_list("user_id", flat=True)).order_by(
            "first_name", "last_name", "username"
        )
        self.fields["user"] = forms.ModelChoiceField(
            queryset=participant_users,
            empty_label="Select a youth member",
            label="Youth member",
        )
        self.order_fields(("branch", "event", "user", "status", "checked_in_at", "checked_out_at", "method"))
        self.fields["branch"].help_text = "Choose one branch or All branches. Regional events are available in either scope."
        self.fields["event"].help_text = "Choose the event this attendance record belongs to."
        self.fields["user"].help_text = "Only active youth profiles are available for new records."
        self.fields["method"].help_text = "For example: manual, QR, or import."
        for field in self.fields.values():
            field.widget.attrs["class"] = "input input-bordered input-sm w-full rounded-xl bg-white"
        for name in ("event", "user", "status"):
            self.fields[name].widget.attrs["class"] = "select select-bordered select-sm w-full rounded-xl bg-white"
        self.fields["branch"].widget.attrs["class"] = "select select-bordered select-sm w-full rounded-xl bg-white"

    def clean(self):
        cleaned = super().clean()
        event = cleaned.get("event")
        user = cleaned.get("user")
        status = cleaned.get("status")
        branch_scope = cleaned.get("branch") or ALL_BRANCHES
        checked_in_at = cleaned.get("checked_in_at")
        checked_out_at = cleaned.get("checked_out_at")

        if not self.instance.pk and event and event.status in (Event.Status.CANCELLED, Event.Status.ARCHIVED):
            self.add_error("event", "Attendance cannot be added to a cancelled or archived event.")
        youth_profile = getattr(user, "youth_profile", None) if user else None
        if user and not youth_profile:
            self.add_error("user", "This account does not have a linked youth profile.")
        if event and user and youth_profile and not event.is_regional:
            if youth_profile.branch_id != event.branch_id:
                self.add_error("user", "This youth member belongs to a different branch than the selected event.")
        if event and not available_events(branch_scope).filter(pk=event.pk).exists():
            self.add_error("event", "Choose an event within the selected branch scope.")
        if event and user and not eligible_youth(
            branch_scope,
            event=event,
            include_user_id=self.instance.user_id if self.instance.pk else None,
        ).filter(user_id=user.pk).exists():
            self.add_error("user", "Choose an active youth member eligible for this event and branch scope.")
        if checked_out_at and not checked_in_at:
            self.add_error("checked_out_at", "A check-out time requires a check-in time.")
        elif checked_in_at and checked_out_at and checked_out_at < checked_in_at:
            self.add_error("checked_out_at", "Check-out must be later than check-in.")
        if status not in ATTENDED_STATUSES:
            cleaned["checked_in_at"] = None
            cleaned["checked_out_at"] = None
        if event and user:
            duplicate = Attendance.objects.filter(event=event, user=user).exclude(pk=self.instance.pk)
            if duplicate.exists():
                self.add_error(
                    "user",
                    f"Attendance has already been recorded for {user.get_full_name() or user.username} at {event.title}. Edit the existing individual record instead.",
                )
        return cleaned

    def save(self, commit=True):
        attendance = super().save(commit=False)
        if attendance.status in ATTENDED_STATUSES and not attendance.checked_in_at:
            from django.utils import timezone

            attendance.checked_in_at = timezone.now()
        if commit:
            attendance.save()
        return attendance