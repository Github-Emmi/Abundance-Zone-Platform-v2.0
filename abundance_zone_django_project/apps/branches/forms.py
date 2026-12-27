from django import forms

from apps.accounts.models import User

from .models import Branch


class BranchForm(forms.ModelForm):
    class Meta:
        model = Branch
        fields = ("name", "code", "address", "coordinator", "is_active")
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "Branch name"}),
            "code": forms.TextInput(attrs={"placeholder": "Short branch code"}),
            "address": forms.Textarea(attrs={"rows": 4, "placeholder": "Branch address"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["coordinator"].queryset = User.objects.filter(
            role__in=(User.Role.SUPER_ADMIN, User.Role.BRANCH_COORDINATOR),
            is_active=True,
        ).order_by("first_name", "last_name", "username")
        self.fields["coordinator"].required = False
        self.fields["coordinator"].empty_label = "Assign a branch coordinator"
        for name, field in self.fields.items():
            if name == "is_active":
                continue
            classes = "textarea textarea-bordered w-full rounded-xl bg-white" if name == "address" else "input input-bordered w-full rounded-xl bg-white"
            if name == "coordinator":
                classes = "select select-bordered w-full rounded-xl bg-white"
            field.widget.attrs.setdefault("class", classes)

    def clean_code(self):
        code = self.cleaned_data["code"].strip().upper()
        if len(code) < 2:
            raise forms.ValidationError("Branch code must contain at least 2 characters.")
        return code

    def clean_name(self):
        name = " ".join(self.cleaned_data["name"].split())
        if len(name) < 3:
            raise forms.ValidationError("Branch name must contain at least 3 characters.")
        return name
