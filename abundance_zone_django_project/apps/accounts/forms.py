from django import forms
from django.contrib.auth.password_validation import validate_password
from apps.branches.models import Branch
from apps.departments.models import Department

from .models import User


class ManagedUserForm(forms.ModelForm):
    class Meta:
        model = User
        fields = (
            "username",
            "first_name",
            "last_name",
            "email",
            "phone",
            "role",
            "branch",
            "department",
            "is_verified",
        )
        widgets = {
            "username": forms.TextInput(attrs={"autocomplete": "off"}),
            "email": forms.EmailInput(attrs={"autocomplete": "email"}),
            "role": forms.Select(),
            "branch": forms.Select(),
            "department": forms.Select(),
            "is_verified": forms.CheckboxInput(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["branch"].queryset = Branch.objects.order_by("name")
        self.fields["department"].queryset = Department.objects.select_related("branch").order_by("branch__name", "name")
        self.fields["branch"].required = False
        self.fields["department"].required = False
        self.fields["is_verified"].label = "Email verified"
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "input input-bordered w-full rounded-xl bg-white")
        self.fields["role"].widget.attrs["class"] = "select select-bordered w-full rounded-xl bg-white"
        self.fields["branch"].widget.attrs["class"] = "select select-bordered w-full rounded-xl bg-white"
        self.fields["department"].widget.attrs["class"] = "select select-bordered w-full rounded-xl bg-white"
        self.fields["is_verified"].widget.attrs["class"] = "checkbox checkbox-sm"

    def clean_email(self):
        email = self.cleaned_data.get("email", "").strip()
        if email and User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("An account already uses this email address.")
        return email

    def clean(self):
        cleaned = super().clean()
        role = cleaned.get("role")
        branch = cleaned.get("branch")
        department = cleaned.get("department")

        if role == User.Role.SUPER_ADMIN:
            cleaned["branch"] = None
            cleaned["department"] = None
        elif role == User.Role.BRANCH_COORDINATOR:
            if not branch:
                self.add_error("branch", "Choose the branch this coordinator manages.")
            cleaned["department"] = None
            if branch:
                assigned = branch.coordinator_id
                if assigned and assigned != self.instance.pk:
                    self.add_error("branch", "This branch already has a coordinator. Reassign it from Branch Management first.")
        elif role == User.Role.DEPARTMENT_LEADER:
            if not department:
                self.add_error("department", "Choose the department this leader manages.")
            elif branch and department.branch_id != branch.pk:
                self.add_error("department", "The selected department belongs to a different branch.")
            elif not branch:
                cleaned["branch"] = department.branch
            if department and department.leader_id and department.leader_id != self.instance.pk:
                self.add_error("department", "This department already has a leader assigned.")
        elif department and not branch:
            self.add_error("branch", "Choose the branch that owns this department.")
        elif department and branch and department.branch_id != branch.pk:
            self.add_error("department", "The selected department belongs to a different branch.")
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        if not user.is_superuser:
            user.is_staff = user.role == User.Role.SUPER_ADMIN
        if commit:
            user.save()
            self.save_m2m()
        return user


class ManagedUserCreateForm(ManagedUserForm):
    password1 = forms.CharField(
        label="Initial password",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password", "class": "input input-bordered w-full rounded-xl bg-white"}),
    )
    password2 = forms.CharField(
        label="Confirm password",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password", "class": "input input-bordered w-full rounded-xl bg-white"}),
    )

    def clean(self):
        cleaned = super().clean()
        password1 = cleaned.get("password1")
        password2 = cleaned.get("password2")
        if password1 and password2 and password1 != password2:
            self.add_error("password2", "The passwords do not match.")
        if password1:
            validate_password(password1, self.instance)
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password1"])
        if not user.is_superuser:
            user.is_staff = user.role == User.Role.SUPER_ADMIN
        if commit:
            user.save()
            self.save_m2m()
        return user


class PersonalProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ("first_name", "last_name", "phone")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "input input-bordered w-full rounded-xl bg-white")
