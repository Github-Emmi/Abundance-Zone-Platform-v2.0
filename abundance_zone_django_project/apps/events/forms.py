from django import forms
from django.core.exceptions import ValidationError
from django.contrib.auth import get_user_model
from apps.accounts.decorators import effective_role
from apps.branches.models import Branch
from apps.departments.models import Department

from .models import Event


class BranchSelectionField(forms.ModelChoiceField):
    def __init__(self, *args, **kwargs):
        self.allow_all_branches = False
        super().__init__(*args, **kwargs)

    def to_python(self, value):
        if value == "__all__":
            if self.allow_all_branches:
                return None
            raise ValidationError("Select a branch you are allowed to manage.", code="invalid_choice")
        return super().to_python(value)


class DepartmentCheckboxSelectMultiple(forms.CheckboxSelectMultiple):
    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        option = super().create_option(name, value, label, selected, index, subindex, attrs)
        department = getattr(value, "instance", None)
        if department:
            option["attrs"]["data-branch-id"] = str(department.branch_id)
        return option


class EventForm(forms.ModelForm):
    branch = BranchSelectionField(queryset=Branch.objects.none(), required=False)
    target_roles = forms.MultipleChoiceField(
        choices=get_user_model().Role.choices,
        required=False,
        widget=forms.CheckboxSelectMultiple,
        help_text="Leave blank to target all eligible roles.",
    )

    class Meta:
        model = Event
        fields = (
            "title", "description", "event_type", "status", "branch", "departments", "starts_at", "ends_at",
            "venue", "capacity", "is_recurring", "is_regional", "target_roles",
        )
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
            "starts_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
            "ends_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
            "target_roles": forms.CheckboxSelectMultiple(),
            "departments": DepartmentCheckboxSelectMultiple(),
        }

    def __init__(self, *args, **kwargs):
        self.request_user = kwargs.pop("request_user", None)
        super().__init__(*args, **kwargs)
        self.fields["starts_at"].input_formats = ["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S%z"]
        self.fields["ends_at"].input_formats = ["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S%z"]
        self.fields["branch"].required = False
        self.fields["ends_at"].required = False
        self.fields["capacity"].required = self.instance.status == Event.Status.COMPLETED
        self.fields["capacity"].help_text = "Optional until the event is marked Completed; completed events require a capacity value."
        self.fields["is_recurring"].help_text = "Marks this event as recurring. Future occurrences are not generated automatically."
        self.fields["is_regional"].help_text = "Automatically enabled for All branches. Choose one branch to make this a branch event."

        role = effective_role(self.request_user) if self.request_user else None
        branches = Branch.objects.filter(is_active=True)
        if role == "BRANCH_COORDINATOR":
            branches = branches.filter(coordinator=self.request_user)
        elif role == "DEPARTMENT_LEADER":
            led_departments = self.request_user.led_departments.all()
            branches = branches.filter(pk__in=led_departments.values("branch_id"))
            self.fields["departments"].queryset = led_departments.filter(is_active=True).order_by("name")
        allowed_branches = list(branches.order_by("name"))
        self.fields["branch"].queryset = branches
        self.fields["branch"].allow_all_branches = role == "SUPER_ADMIN" or bool(self.request_user and self.request_user.is_superuser)
        branch_choices = [("", "Select a branch")]
        if self.fields["branch"].allow_all_branches:
            branch_choices.append(("__all__", "All branches (regional event)"))
        branch_choices.extend((str(branch.pk), str(branch)) for branch in allowed_branches)
        self.fields["branch"].choices = branch_choices
        if not self.is_bound and self.instance.pk and self.instance.is_regional:
            self.initial["branch"] = "__all__"

        if role != "DEPARTMENT_LEADER":
            department_queryset = Department.objects.filter(branch__in=allowed_branches, is_active=True)
            selected_branch = self.data.get("branch") if self.is_bound else None if self.fields["branch"].allow_all_branches else self.instance.branch_id
            if selected_branch and selected_branch != "__all__":
                department_queryset = department_queryset.filter(branch_id=selected_branch)
            if self.instance.pk:
                department_queryset = department_queryset | Department.objects.filter(
                    pk__in=self.instance.departments.values("pk"),
                    branch__in=allowed_branches,
                )
            self.fields["departments"].queryset = department_queryset.distinct().order_by("branch__name", "name")
        self.fields["departments"].help_text = "Choose departments for the selected branch. All branches exposes departments across your authorized branches."
        self.fields["is_regional"].widget.attrs.update({"data-regional-toggle": "", "disabled": True})
        self.fields["branch"].widget.attrs.update({"data-event-branch": "", "class": "select select-bordered w-full rounded-xl bg-white"})

    def clean(self):
        cleaned = super().clean()
        branch = cleaned.get("branch")
        all_branches_selected = self.data.get("branch") == "__all__" if self.is_bound else bool(self.instance.pk and self.instance.is_regional)
        starts_at = cleaned.get("starts_at")
        ends_at = cleaned.get("ends_at")
        capacity = cleaned.get("capacity")
        departments = cleaned.get("departments")
        status = cleaned.get("status")

        if all_branches_selected:
            if not self.fields["branch"].allow_all_branches:
                self.add_error("branch", "Only Super Admins can create or edit an event across all branches.")
            cleaned["branch"] = None
            cleaned["is_regional"] = True
        elif branch:
            cleaned["is_regional"] = False
        else:
            cleaned["is_regional"] = False
            self.add_error("branch", "Select one branch or choose All branches.")
        if starts_at and ends_at and ends_at <= starts_at:
            self.add_error("ends_at", "Event end time must be after its start time.")
        if capacity is not None and capacity < 1:
            self.add_error("capacity", "Capacity must be at least one, or leave it blank for unlimited attendance.")
        if status == Event.Status.COMPLETED and capacity is None:
            self.add_error("capacity", "Capacity is required when an event is Completed.")
        if not all_branches_selected and branch and departments and departments.exclude(branch=branch).exists():
            self.add_error("departments", "Every targeted department must belong to the selected branch.")
        return cleaned

    def save(self, commit=True):
        event = super().save(commit=False)
        event.target_roles = list(self.cleaned_data.get("target_roles", []))
        if self.request_user and not event.pk:
            event.created_by = self.request_user
        if event.is_regional:
            event.branch = None
        if commit:
            event.save()
            self.save_m2m()
        return event