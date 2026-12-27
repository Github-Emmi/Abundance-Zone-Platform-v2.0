from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import CreateView, DetailView, UpdateView

from apps.accounts.decorators import effective_role
from apps.branches.models import Branch
from apps.youths.models import Youth

from .forms import DepartmentForm
from .models import Department


class SuperAdminDepartmentMixin(LoginRequiredMixin):
	def dispatch(self, request, *args, **kwargs):
		if request.user.is_authenticated and effective_role(request.user) != "SUPER_ADMIN":
			raise PermissionDenied("Super Administrator access is required.")
		return super().dispatch(request, *args, **kwargs)


class DepartmentCreatePermissionMixin(LoginRequiredMixin):
	def dispatch(self, request, *args, **kwargs):
		if request.user.is_authenticated and effective_role(request.user) not in {
			"SUPER_ADMIN",
			"BRANCH_COORDINATOR",
		}:
			raise PermissionDenied("Department creation is available to Super Admins and Branch Coordinators.")
		return super().dispatch(request, *args, **kwargs)


class DepartmentEditPermissionMixin(LoginRequiredMixin):
	def dispatch(self, request, *args, **kwargs):
		if request.user.is_authenticated and effective_role(request.user) not in {
			"SUPER_ADMIN",
			"BRANCH_COORDINATOR",
		}:
			raise PermissionDenied("Department editing is available to Super Admins and Branch Coordinators.")
		return super().dispatch(request, *args, **kwargs)


class DepartmentDashboardView(SuperAdminDepartmentMixin, View):
	page_size = 20

	def get(self, request):
		query = request.GET.get("q", "").strip()[:120]
		status = request.GET.get("status", "").strip()
		branch_id = request.GET.get("branch", "").strip()

		departments = Department.objects.select_related("branch", "leader").annotate(
			youth_count=Count(
				"youths",
				filter=~Q(youths__status=Youth.Status.ARCHIVED),
				distinct=True,
			)
		).order_by("branch__name", "name")

		if query:
			departments = departments.filter(
				Q(name__icontains=query)
				| Q(branch__name__icontains=query)
				| Q(branch__code__icontains=query)
				| Q(leader__first_name__icontains=query)
				| Q(leader__last_name__icontains=query)
				| Q(leader__username__icontains=query)
			)
		if status == "active":
			departments = departments.filter(is_active=True)
		elif status == "inactive":
			departments = departments.filter(is_active=False)
		if branch_id.isdigit():
			departments = departments.filter(branch_id=int(branch_id))

		page_obj = Paginator(departments, self.page_size).get_page(request.GET.get("page"))
		totals = Department.objects.aggregate(
			total_count=Count("pk"),
			active_count=Count("pk", filter=Q(is_active=True)),
			inactive_count=Count("pk", filter=Q(is_active=False)),
			unassigned_leader_count=Count("pk", filter=Q(leader__isnull=True)),
		)
		totals["assigned_youth_count"] = Youth.objects.exclude(
			status=Youth.Status.ARCHIVED
		).filter(department__isnull=False).count()

		context = {
			"page_title": "Departments",
			"page_eyebrow": "Network management",
			"page_description": "Manage departments, branch assignments, and department leaders.",
			"departments": page_obj.object_list,
			"page_obj": page_obj,
			"branches": Branch.objects.order_by("name"),
			"query": query,
			"selected_status": status,
			"selected_branch": branch_id,
			**totals,
		}
		template_name = (
			"departments/partials/department_table.html"
			if getattr(request, "htmx", False)
			else "departments/dashboard.html"
		)
		return render(request, template_name, context)


class DepartmentFormConcurrencyMixin:
	success_action = "saved"

	def form_valid(self, form):
		try:
			with transaction.atomic():
				response = super().form_valid(form)
		except IntegrityError:
			form.add_error("name", "A department with this name already exists in this branch.")
			return self.form_invalid(form)
		messages.success(self.request, f"Department '{self.object.name}' {self.success_action} successfully.")
		return response


class DepartmentCreateView(DepartmentCreatePermissionMixin, DepartmentFormConcurrencyMixin, CreateView):
	model = Department
	form_class = DepartmentForm
	template_name = "departments/form.html"
	success_url = reverse_lazy("departments:dashboard")
	success_action = "created"

	def get_form_kwargs(self):
		kwargs = super().get_form_kwargs()
		kwargs["user"] = self.request.user
		return kwargs

	def get_success_url(self):
		if effective_role(self.request.user) == "BRANCH_COORDINATOR":
			return reverse_lazy("departments:create")
		return self.success_url

	def get_context_data(self, **kwargs):
		context = super().get_context_data(**kwargs)
		context["selected_branch"] = context["form"].selected_branch
		context["is_branch_coordinator"] = effective_role(self.request.user) == "BRANCH_COORDINATOR"
		context.update({
			"page_title": "Create department",
			"page_eyebrow": "Department management",
			"page_description": "Add a department and assign it to a branch.",
		})
		return context


class DepartmentBranchDetailsView(DepartmentCreatePermissionMixin, View):
	def get(self, request):
		form = DepartmentForm(user=request.user, initial={"branch": request.GET.get("branch")})
		return render(request, "departments/partials/branch_details.html", {
			"form": form,
			"selected_branch": form.selected_branch,
		})


class DepartmentUpdateView(DepartmentEditPermissionMixin, DepartmentFormConcurrencyMixin, UpdateView):
	model = Department
	form_class = DepartmentForm
	template_name = "departments/form.html"
	context_object_name = "department"
	success_url = reverse_lazy("departments:dashboard")
	success_action = "updated"

	def get_queryset(self):
		queryset = super().get_queryset()
		if effective_role(self.request.user) == "BRANCH_COORDINATOR":
			queryset = queryset.filter(branch__coordinator=self.request.user)
		return queryset

	def get_form_kwargs(self):
		kwargs = super().get_form_kwargs()
		kwargs["user"] = self.request.user
		return kwargs

	def get_success_url(self):
		if effective_role(self.request.user) == "BRANCH_COORDINATOR":
			return reverse_lazy("departments:edit", kwargs={"pk": self.object.pk})
		return self.success_url

	def get_context_data(self, **kwargs):
		context = super().get_context_data(**kwargs)
		context["selected_branch"] = context["form"].selected_branch
		context["is_branch_coordinator"] = effective_role(self.request.user) == "BRANCH_COORDINATOR"
		context.update({
			"page_title": f"Edit {self.object.name}",
			"page_eyebrow": "Department management",
			"page_description": "Update department details, branch, leader, or status.",
		})
		return context

class DepartmentDetailView(SuperAdminDepartmentMixin, DetailView):
	model = Department
	queryset = Department.objects.select_related("branch", "leader").annotate(
		youth_count=Count(
			"youths",
			filter=~Q(youths__status=Youth.Status.ARCHIVED),
			distinct=True,
		)
	)
	template_name = "departments/detail.html"
	context_object_name = "department"


class DepartmentStatusView(SuperAdminDepartmentMixin, View):
	def post(self, request, pk):
		department = get_object_or_404(Department, pk=pk)
		requested_status = request.POST.get("status")
		if requested_status not in {"active", "inactive"}:
			return redirect("departments:dashboard")

		department.is_active = requested_status == "active"
		department.save(update_fields=["is_active"])
		label = "activated" if department.is_active else "deactivated"
		messages.success(request, f"Department '{department.name}' {label}.")
		return redirect("departments:dashboard")
