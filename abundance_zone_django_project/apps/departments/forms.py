from typing import ClassVar

from django import forms
from django.urls import reverse

from apps.accounts.decorators import effective_role
from apps.accounts.models import User
from apps.branches.models import Branch
from apps.youths.models import Youth

from .models import Department


class DepartmentForm(forms.ModelForm):
    class Meta:
        model = Department
        fields = ("name", "description", "branch", "is_active")
        widgets: ClassVar[dict] = {
            "name": forms.TextInput(attrs={"placeholder": "Department name"}),
            "description": forms.Textarea(attrs={"rows": 4, "placeholder": "Department description"}),
        }

    def __init__(self, *args, **kwargs):
        self.request_user = kwargs.pop("user", None)
        super().__init__(*args, **kwargs)
        self.is_create = self.instance._state.adding
        branches = Branch.objects.order_by("name")
        if self.request_user:
            role = effective_role(self.request_user)
            if role == User.Role.BRANCH_COORDINATOR:
                branches = branches.filter(coordinator=self.request_user)
            elif role != User.Role.SUPER_ADMIN:
                branches = branches.none()
        self.fields["branch"].queryset = branches
        self.fields["branch"].widget.attrs.update({
            "hx-get": reverse("departments:branch_details"),
            "hx-trigger": "change",
            "hx-target": "#branch-details",
            "hx-swap": "outerHTML",
        })
        self.fields["leader_youth"] = forms.ModelChoiceField(
            queryset=Youth.objects.none(),
            required=False,
            label="Department leader",
            empty_label="No leader assigned",
        )

        selected_branch = self.selected_branch
        if selected_branch:
            self.fields["leader_youth"].queryset = Youth.objects.filter(
                branch=selected_branch,
                user__is_active=True,
            ).exclude(status=Youth.Status.ARCHIVED).select_related("user").order_by(
                "user__first_name", "user__last_name", "user__username"
            )
        if not self.is_create and self.instance.leader_id:
            self.initial["leader_youth"] = Youth.objects.filter(
                user_id=self.instance.leader_id,
                branch=self.instance.branch,
            ).first()

        for name, field in self.fields.items():
            if name == "is_active":
                continue
            if name == "description":
                classes = "textarea textarea-bordered w-full rounded-xl bg-white"
            elif name in ("branch", "leader_youth"):
                classes = "select select-bordered w-full rounded-xl bg-white"
            else:
                classes = "input input-bordered w-full rounded-xl bg-white"
            field.widget.attrs.setdefault("class", classes)

    @property
    def selected_branch(self):
        branch_id = self.data.get(self.add_prefix("branch")) if self.is_bound else None
        branch_id = branch_id or self.initial.get("branch") or self.instance.branch_id
        if not branch_id:
            return None
        return self.fields["branch"].queryset.select_related("coordinator").filter(pk=branch_id).first()

    def clean_name(self):
        return " ".join(self.cleaned_data["name"].split())

    def clean(self):
        cleaned_data = super().clean()
        branch = cleaned_data.get("branch")
        youth = cleaned_data.get("leader_youth")
        if branch and youth and youth.branch_id != branch.pk:
            self.add_error("leader_youth", "The department leader must belong to the selected branch.")
        return cleaned_data

    def save(self, commit=True):
        department = super().save(commit=False)
        youth = self.cleaned_data.get("leader_youth")
        department.leader = youth.user if youth else None

        def promote_leader():
            if youth:
                youth.department = department
                youth.save(update_fields=["department"])
                youth.user.role = User.Role.DEPARTMENT_LEADER
                youth.user.save(update_fields=["role"])

        if commit:
            department.save()
            self.save_m2m()
            promote_leader()
        else:
            save_m2m = self.save_m2m

            def save_m2m_and_promote():
                save_m2m()
                promote_leader()

            self.save_m2m = save_m2m_and_promote
        return department