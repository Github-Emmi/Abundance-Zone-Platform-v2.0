import csv
from io import TextIOWrapper
from django.contrib.auth import get_user_model

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, UpdateView
from django.utils.text import slugify

from apps.accounts.decorators import effective_role
from apps.branches.models import Branch
from apps.departments.models import Department
from apps.ai.services import AttendanceRiskPredictor
from apps.attendance.models import Attendance
from apps.events.models import Event
from django.utils import timezone

from .forms import YouthForm
from .models import Youth

User = get_user_model()


class SuperAdminYouthRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    login_url = "accounts:login"

    def test_func(self):
        return effective_role(self.request.user) == "SUPER_ADMIN"

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            raise PermissionDenied("Super Administrator access is required for youth administration.")
        return super().handle_no_permission()


class YouthQuerysetMixin(SuperAdminYouthRequiredMixin):
    model = Youth

    def get_queryset(self):
        queryset = Youth.objects.select_related("user", "branch", "department")
        params = self.request.GET
        query = params.get("q", "").strip()
        if query:
            queryset = queryset.filter(
                Q(user__first_name__icontains=query)
                | Q(user__last_name__icontains=query)
                | Q(user__username__icontains=query)
                | Q(user__email__icontains=query)
                | Q(user__phone__icontains=query)
            )
        for parameter, field in (("status", "status"), ("branch", "branch_id"), ("department", "department_id"), ("gender", "gender")):
            value = params.get(parameter, "").strip()
            if value:
                queryset = queryset.filter(**{field: value})
        ordering = params.get("sort", "joined_at")
        allowed_ordering = {"joined_at", "-joined_at", "user__first_name", "-user__first_name", "risk_score", "-risk_score", "engagement_score", "-engagement_score"}
        if ordering in allowed_ordering:
            queryset = queryset.order_by(ordering, "pk")
        return queryset


class YouthListView(YouthQuerysetMixin, ListView):
    template_name = "youths/list.html"
    context_object_name = "youths"
    paginate_by = 12

    def get_template_names(self):
        if getattr(self.request, "htmx", False):
            return ["youths/partials/results.html"]
        return [self.template_name]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({
            "page_title": "Youth Management",
            "page_eyebrow": "People and membership",
            "page_description": "Search, review, and manage youth profiles across all branches.",
            "filters": {
                "q": self.request.GET.get("q", ""),
                "status": self.request.GET.get("status", ""),
                "branch": self.request.GET.get("branch", ""),
                "department": self.request.GET.get("department", ""),
                "gender": self.request.GET.get("gender", ""),
                "sort": self.request.GET.get("sort", "joined_at"),
            },
            "branches": Branch.objects.filter(is_active=True).order_by("name"),
            "departments": Department.objects.filter(is_active=True).select_related("branch").order_by("name"),
            "statuses": Youth.Status.choices,
            "genders": Youth._meta.get_field("gender").choices,
            "status_counts": Youth.objects.values("status").annotate(total=Count("id")),
            "total_youths": Youth.objects.exclude(status=Youth.Status.ARCHIVED).count(),
            "active_youths": Youth.objects.filter(status=Youth.Status.ACTIVE).count(),
            "at_risk_youths": Youth.objects.filter(status=Youth.Status.AT_RISK).count(),
            "pending_youths": Youth.objects.filter(status=Youth.Status.PENDING).count(),
            "admin_records_url": "/admin/youths/youth/",
        })
        return context


class YouthCreateView(SuperAdminYouthRequiredMixin, CreateView):
    model = Youth
    form_class = YouthForm
    template_name = "youths/form.html"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["request_user"] = self.request.user
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({"page_title": "Register youth", "page_eyebrow": "Youth management", "page_description": "Create a youth profile and linked platform account."})
        return context

    def form_valid(self, form):
        try:
            with transaction.atomic():
                self.object = form.save()
        except Exception as exc:
            form.add_error(None, f"Unable to register this youth: {exc}")
            return self.form_invalid(form)
        messages.success(self.request, f"{self.object} was registered successfully.")
        return redirect("youths:detail", pk=self.object.pk)


class YouthUpdateView(SuperAdminYouthRequiredMixin, UpdateView):
    model = Youth
    form_class = YouthForm
    template_name = "youths/form.html"
    context_object_name = "youth"

    def get_queryset(self):
        return Youth.objects.select_related("user", "branch", "department")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["request_user"] = self.request.user
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({"page_title": f"Edit {self.object}", "page_eyebrow": "Youth management", "page_description": "Update profile details, branch assignment, and membership status."})
        return context

    def form_valid(self, form):
        with transaction.atomic():
            self.object = form.save()
        messages.success(self.request, f"{self.object} was updated.")
        return redirect("youths:detail", pk=self.object.pk)


class YouthDetailView(YouthQuerysetMixin, DetailView):
    template_name = "youths/detail.html"
    context_object_name = "youth"

    def get_queryset(self):
        return Youth.objects.select_related("user", "branch", "department")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        youth = self.object
        context.update({
            "page_title": str(youth),
            "page_eyebrow": "Youth profile",
            "attendance_records": Attendance.objects.filter(user=youth.user).select_related("event").order_by("-checked_in_at")[:8],
            "upcoming_events": Event.objects.filter(branch=youth.branch, starts_at__gte=timezone.now()).order_by("starts_at")[:5],
            "pledges": youth.user.pledges.order_by("-created_at")[:5],
            "admin_record_url": f"/admin/youths/youth/{youth.pk}/change/",
        })
        return context


class YouthArchiveView(SuperAdminYouthRequiredMixin, View):
    http_method_names = ["post"]

    def post(self, request, pk):
        youth = get_object_or_404(Youth.objects.select_related("user"), pk=pk)
        youth.status = Youth.Status.ARCHIVED
        youth.save(update_fields=["status"])
        messages.success(request, f"{youth} was archived. The profile and history were retained.")
        return redirect("youths:list")


class YouthBulkArchiveView(SuperAdminYouthRequiredMixin, View):
    http_method_names = ["post"]

    def post(self, request):
        ids = request.POST.getlist("selected_youth")
        if not ids:
            messages.warning(request, "Select at least one youth record first.")
        else:
            updated = Youth.objects.filter(pk__in=ids).exclude(status=Youth.Status.ARCHIVED).update(status=Youth.Status.ARCHIVED)
            messages.success(request, f"{updated} youth profile(s) archived. Existing history was retained.")
        return redirect("youths:list")


class YouthExportView(YouthQuerysetMixin, View):
    def get(self, request):
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="abundance-zone-youth.csv"'
        response.write("\ufeff")
        writer = csv.writer(response)
        writer.writerow(["First name", "Last name", "Email", "Phone", "Branch", "Department", "Status", "Gender", "Date of birth", "Joined", "Engagement", "Risk"])
        for youth in self.get_queryset():
            writer.writerow([youth.user.first_name, youth.user.last_name, youth.user.email, youth.user.phone, youth.branch.name, youth.department.name, youth.status, youth.gender, youth.date_of_birth or "", youth.joined_at, youth.engagement_score, youth.risk_score])
        return response


class YouthImportView(SuperAdminYouthRequiredMixin, View):
    template_name = "youths/import.html"
    max_bytes = 5 * 1024 * 1024

    def get(self, request):
        return render(request, self.template_name, {
            "page_title": "Import youth",
            "page_eyebrow": "Youth management",
            "import_errors": request.session.pop("youth_import_errors", []),
        })

    def post(self, request):
        upload = request.FILES.get("file")
        if not upload:
            messages.error(request, "Choose a CSV file to import.")
            return redirect("youths:import")
        if upload.size > self.max_bytes:
            messages.error(request, "The CSV must be 5 MB or smaller.")
            return redirect("youths:import")
        if not upload.name.lower().endswith(".csv"):
            messages.error(request, "Upload a .csv file.")
            return redirect("youths:import")

        try:
            reader = csv.DictReader(TextIOWrapper(upload.file, encoding="utf-8-sig", newline=""))
            required = {"first_name", "last_name", "branch_code", "department"}
            if not reader.fieldnames or not required.issubset({name.strip().lower() for name in reader.fieldnames}):
                messages.error(request, "CSV headers must include first_name, last_name, branch_code, and department.")
                return redirect("youths:import")
        except (UnicodeDecodeError, csv.Error):
            messages.error(request, "Could not read the CSV. Save it as UTF-8 and try again.")
            return redirect("youths:import")

        header_map = {name.strip().lower(): name for name in reader.fieldnames}
        imported = 0
        errors = []
        for line_number, raw in enumerate(reader, start=2):
            row = {key: (raw.get(original) or "").strip() for key, original in header_map.items()}
            try:
                branch = Branch.objects.get(code__iexact=row["branch_code"], is_active=True)
                department = Department.objects.get(branch=branch, name__iexact=row["department"], is_active=True)
                if not row["first_name"] or not row["last_name"]:
                    raise ValueError("first_name and last_name are required")
                email = row.get("email", "")
                if email and User.objects.filter(email__iexact=email).exists():
                    raise ValueError("email is already assigned to an account")
                with transaction.atomic():
                    base_username = slugify(f"{row['first_name']}.{row['last_name']}").replace("-", "")[:120] or "youth"
                    username = base_username
                    suffix = 1
                    while User.objects.filter(username=username).exists():
                        suffix += 1
                        username = f"{base_username[:130]}{suffix}"
                    youth_user = User(
                        username=username,
                        first_name=row["first_name"],
                        last_name=row["last_name"],
                        email=email,
                        phone=row.get("phone", ""),
                        role=User.Role.YOUTH_MEMBER,
                        branch=branch,
                        department=department,
                    )
                    youth_user.set_unusable_password()
                    youth_user.save()
                    Youth.objects.create(
                        user=youth_user,
                        branch=branch,
                        department=department,
                        status=row.get("status") or Youth.Status.PENDING,
                        gender=row.get("gender", ""),
                        address=row.get("address", ""),
                    )
                imported += 1
            except (Branch.DoesNotExist, Department.DoesNotExist, ValueError) as exc:
                errors.append(f"Row {line_number}: {exc}")

        if imported:
            messages.success(request, f"Imported {imported} youth profile(s).")
        if errors:
            request.session["youth_import_errors"] = errors[:100]
            messages.warning(request, f"{len(errors)} row(s) were skipped. Review the error list below.")
        return redirect("youths:import")
