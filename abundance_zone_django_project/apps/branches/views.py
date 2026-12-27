from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Sum
from django.shortcuts import get_object_or_404, render
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import CreateView, DeleteView, UpdateView

from apps.accounts.decorators import effective_role

from .forms import BranchForm
from .models import Branch


class SuperAdminBranchMixin(LoginRequiredMixin):
    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and effective_role(request.user) != "SUPER_ADMIN":
            raise PermissionDenied("Super Administrator access is required.")
        return super().dispatch(request, *args, **kwargs)


class BranchDashboardView(SuperAdminBranchMixin, View):
    def get(self, request):
        query = request.GET.get("q", "").strip()
        status = request.GET.get("status", "").strip()
        branches = Branch.objects.select_related("coordinator").annotate(
            youth_count=Count("youths", distinct=True),
            department_count=Count("departments", distinct=True),
            event_count=Count("events", distinct=True),
        ).order_by("name")
        if query:
            branches = branches.filter(name__icontains=query) | branches.filter(code__icontains=query) | branches.filter(address__icontains=query)
        if status == "active":
            branches = branches.filter(is_active=True)
        elif status == "inactive":
            branches = branches.filter(is_active=False)

        from apps.finance.models import Payment

        all_branches = Branch.objects.all()
        context = {
            "page_title": "Branches",
            "page_eyebrow": "Network management",
            "page_description": "Monitor branch coverage, coordinators, youth, departments, events, and financial activity.",
            "branches": branches,
            "active_branch_count": all_branches.filter(is_active=True).count(),
            "inactive_branch_count": all_branches.filter(is_active=False).count(),
            "total_youth_count": sum(branch.youth_count for branch in branches),
            "total_department_count": sum(branch.department_count for branch in branches),
            "total_event_count": sum(branch.event_count for branch in branches),
            "query": query,
            "selected_status": status,
        }
        return render(request, "branches/dashboard.html", context)


class BranchCreateView(SuperAdminBranchMixin, CreateView):
    model = Branch
    form_class = BranchForm
    template_name = "branches/form.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({
            "page_title": "Create branch",
            "page_eyebrow": "Branch management",
            "page_description": "Create a branch and optionally assign an active coordinator.",
        })
        return context

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, f"Branch '{self.object.name}' created successfully.")
        return response

    def get_success_url(self):
        return reverse_lazy("branches:detail", kwargs={"pk": self.object.pk})


class BranchUpdateView(SuperAdminBranchMixin, UpdateView):
    model = Branch
    form_class = BranchForm
    template_name = "branches/form.html"
    context_object_name = "branch"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({
            "page_title": f"Edit {self.object.name}",
            "page_eyebrow": "Branch management",
            "page_description": "Update branch identity, coordinator, address, and availability.",
        })
        return context

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, f"Branch '{self.object.name}' updated successfully.")
        return response

    def get_success_url(self):
        return reverse_lazy("branches:detail", kwargs={"pk": self.object.pk})


class BranchDeleteView(SuperAdminBranchMixin, DeleteView):
    model = Branch
    template_name = "branches/confirm_delete.html"
    success_url = reverse_lazy("branches:dashboard")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({
            "page_title": f"Delete {self.object.name}",
            "page_eyebrow": "Branch management",
            "page_description": "Confirm permanent removal of this branch record.",
        })
        return context

    def form_valid(self, form):
        name = self.object.name
        dependencies = {
            "youth profiles": self.object.youths.count(),
            "departments": self.object.departments.count(),
            "events": self.object.events.count(),
            "pledges": self.object.pledges.count(),
            "transactions": self.object.transactions.count(),
        }
        blocking = {label: count for label, count in dependencies.items() if count}
        if blocking:
            details = ", ".join(f"{count} {label}" for label, count in blocking.items())
            messages.error(self.request, f"Cannot delete '{name}' because it has {details}. Deactivate the branch or reassign these records first.")
            return redirect("branches:detail", pk=self.object.pk)
        response = super().form_valid(form)
        messages.success(self.request, f"Branch '{name}' deleted successfully.")
        return response


class BranchDetailView(SuperAdminBranchMixin, View):
    def get(self, request, pk):
        branch = get_object_or_404(
            Branch.objects.select_related("coordinator").annotate(
                youth_count=Count("youths", distinct=True),
                department_count=Count("departments", distinct=True),
                event_count=Count("events", distinct=True),
            ),
            pk=pk,
        )
        youth_members = branch.youths.select_related("user").order_by("-joined_at")[:12]
        departments = branch.departments.select_related("leader").order_by("name")
        events = branch.events.select_related("created_by").order_by("-starts_at")[:12]
        context = {
            "page_title": branch.name,
            "page_eyebrow": "Branch profile",
            "page_description": branch.address or "Branch profile and operational summary.",
            "branch": branch,
            "youth_members": youth_members,
            "departments": departments,
            "events": events,
        }
        return render(request, "branches/detail.html", context)
