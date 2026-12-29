from typing import ClassVar

from django import forms
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.utils.text import slugify

from apps.departments.models import Department

from .models import Youth

User = get_user_model()


class YouthForm(forms.ModelForm):
    first_name = forms.CharField(max_length=150, label="First name")
    last_name = forms.CharField(max_length=150, label="Last name")
    email = forms.EmailField(required=False)
    phone = forms.CharField(max_length=32, required=False)
    username = forms.CharField(max_length=150, required=False, help_text="Leave blank to generate from the youth's name.")

    class Meta:
        model = Youth
        fields = (
            "branch", "department", "status", "gender", "date_of_birth", "address",
            "is_worker", "photo", "engagement_score", "risk_score",
        )
        widgets: ClassVar[dict] = {
            "date_of_birth": forms.DateInput(attrs={"type": "date"}),
            "address": forms.Textarea(attrs={"rows": 3}),
            "engagement_score": forms.NumberInput(attrs={"min": 0, "max": 100, "step": "0.01"}),
            "risk_score": forms.NumberInput(attrs={"min": 0, "max": 100, "step": "0.01"}),
        }

    def __init__(self, *args, **kwargs):
        self.request_user = kwargs.pop("request_user", None)
        super().__init__(*args, **kwargs)
        self.fields["department"].queryset = Department.objects.select_related("branch").filter(is_active=True)
        self.fields["branch"].queryset = self.fields["branch"].queryset.filter(is_active=True)
        for name, field in self.fields.items():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.update({"class": "checkbox checkbox-sm checkbox-primary"})
            elif isinstance(widget, forms.Select):
                widget.attrs.update({"class": "select select-bordered select-sm w-full min-w-0 rounded-xl bg-white"})
            elif isinstance(widget, forms.Textarea):
                widget.attrs.update({"class": "textarea textarea-bordered w-full min-w-0 rounded-xl bg-white", "rows": 3})
            elif isinstance(widget, forms.ClearableFileInput):
                widget.attrs.update({"class": "file-input file-input-bordered file-input-sm w-full min-w-0 rounded-xl bg-white"})
            else:
                widget.attrs.update({"class": "input input-bordered input-sm w-full min-w-0 rounded-xl bg-white"})

        if self.instance and self.instance.pk:
            linked_user = self.instance.user
            self.fields["first_name"].initial = linked_user.first_name
            self.fields["last_name"].initial = linked_user.last_name
            self.fields["email"].initial = linked_user.email
            self.fields["phone"].initial = linked_user.phone
            self.fields["username"].initial = linked_user.username

    def clean_department(self):
        department = self.cleaned_data["department"]
        branch = self.cleaned_data.get("branch")
        if department and branch and department.branch_id != branch.id:
            raise ValidationError("Choose a department belonging to the selected branch.")
        return department

    def clean_username(self):
        username = self.cleaned_data.get("username", "").strip()
        if username and User.objects.filter(username=username).exclude(pk=getattr(getattr(self.instance, "user", None), "pk", None)).exists():
            raise ValidationError("This username is already in use.")
        return username

    def _available_username(self, preferred):
        base = slugify(preferred).replace("-", "")[:120] or "youth"
        candidate = base
        suffix = 1
        while User.objects.filter(username=candidate).exists():
            suffix += 1
            candidate = f"{base[:130]}{suffix}"
        return candidate

    def save(self, commit=True):
        youth = super().save(commit=False)
        username = self.cleaned_data.get("username") or self._available_username(
            f"{self.cleaned_data['first_name']}.{self.cleaned_data['last_name']}"
        )
        if youth.pk:
            user = youth.user
        else:
            user = User(username=username, role=User.Role.YOUTH_MEMBER, is_active=True)
            user.set_unusable_password()

        user.username = username
        user.first_name = self.cleaned_data["first_name"].strip()
        user.last_name = self.cleaned_data["last_name"].strip()
        user.email = self.cleaned_data.get("email", "").strip()
        user.phone = self.cleaned_data.get("phone", "").strip()
        user.branch = youth.branch
        user.department = youth.department
        if commit:
            user.save()
            youth.user = user
            youth.save()
            self.save_m2m()
        else:
            youth.user = user
        return youth
