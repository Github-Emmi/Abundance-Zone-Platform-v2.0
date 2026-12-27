from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.views.generic import TemplateView
from django.shortcuts import render

from .decorators import effective_role


class SuperAdminModuleView(LoginRequiredMixin, TemplateView):
    """Shared class-based module landing view with server-side role enforcement."""

    template_name = "super_admin/module_page.html"
    page_title = "Administration"
    page_description = "Manage the Abundance Zone platform."
    module_icon = "◈"
    module_actions = ()
    eyebrow = "Administration"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and effective_role(request.user) != "SUPER_ADMIN":
            raise PermissionDenied("Super Administrator access is required.")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({
            "page_title": self.page_title,
            "page_description": self.page_description,
            "module_description": self.page_description,
            "module_icon": self.module_icon,
            "module_actions": self.module_actions,
            "page_eyebrow": self.eyebrow,
        })
        return context


class YouthManagementView(SuperAdminModuleView):
    page_title = "Youth Management"
    page_description = "Review, register, update and organize youth profiles across every branch."
    module_icon = "♙"
    module_actions = (
        {"label": "Open youth records", "url": "/admin/youths/youth/"},
        {"label": "Register youth", "url": "/admin/youths/youth/add/"},
    )


class EventManagementView(SuperAdminModuleView):
    def get(self, request, *args, **kwargs):
        from django.shortcuts import redirect

        return redirect("events:list")


class AttendanceManagementView(SuperAdminModuleView):
    page_title = "Attendance"
    page_description = "Review check-ins and attendance records across all events and branches."
    module_icon = "✓"
    module_actions = ({"label": "Open attendance records", "url": "/admin/attendance/attendance/"},)


class FinanceManagementView(SuperAdminModuleView):
    page_title = "Finance"
    page_description = "Oversee pledges, payments, receipts, and branch financial activity."
    module_icon = "$"

    def get(self, request, *args, **kwargs):
        from django.db.models import Sum
        from django.utils import timezone

        from apps.finance.models import Payment, Pledge, Transaction

        total_pledged = Pledge.objects.aggregate(total=Sum("amount"))["total"] or 0
        total_paid = Pledge.objects.aggregate(total=Sum("amount_paid"))["total"] or 0
        outstanding = max(total_pledged - total_paid, 0)
        fulfillment = round((float(total_paid) / float(total_pledged) * 100), 1) if total_pledged else 0

        context = self.get_context_data(**kwargs)
        context.update({
            "template_name_override": "finance/dashboard.html",
            "total_pledged": total_pledged,
            "total_paid": total_paid,
            "outstanding": outstanding,
            "fulfillment": fulfillment,
            "pledge_count": Pledge.objects.exclude(status=Pledge.Status.CANCELLED).count(),
            "overdue_count": Pledge.objects.filter(status=Pledge.Status.OVERDUE).count(),
            "payment_count": Payment.objects.count(),
            "recent_payments": Payment.objects.select_related("pledge__user", "pledge__branch").order_by("-paid_at")[:8],
            "recent_pledges": Pledge.objects.select_related("user", "branch").order_by("-created_at")[:8],
            "income_total": Transaction.objects.filter(transaction_type=Transaction.Type.INCOME).aggregate(total=Sum("amount"))["total"] or 0,
            "expense_total": Transaction.objects.filter(transaction_type=Transaction.Type.EXPENSE).aggregate(total=Sum("amount"))["total"] or 0,
            "today": timezone.now(),
        })
        return render(request, "finance/dashboard.html", context)


class BranchManagementView(SuperAdminModuleView):
    page_title = "Branches"
    page_description = "Manage branch records and coordinator assignments."
    module_icon = "⌂"

    def get(self, request, *args, **kwargs):
        from django.db.models import Count, Sum

        from apps.branches.models import Branch

        branches = Branch.objects.select_related("coordinator").annotate(
            youth_count=Count("youths", distinct=True),
            department_count=Count("departments", distinct=True),
            event_count=Count("events", distinct=True),
        ).order_by("name")
        context = self.get_context_data(**kwargs)
        context.update({
            "branches": branches,
            "active_branch_count": branches.filter(is_active=True).count(),
            "inactive_branch_count": branches.filter(is_active=False).count(),
            "total_youth_count": sum(branch.youth_count for branch in branches),
            "total_department_count": sum(branch.department_count for branch in branches),
            "total_event_count": sum(branch.event_count for branch in branches),
        })
        return render(request, "branches/dashboard.html", context)


class DepartmentManagementView(SuperAdminModuleView):
    page_title = "Departments"
    page_description = "Manage branch departments and department leader assignments."
    module_icon = "▤"
    module_actions = (
        {"label": "Open departments", "url": "/admin/departments/department/"},
        {"label": "Add department", "url": "/admin/departments/department/add/"},
    )


class AnalyticsManagementView(SuperAdminModuleView):
    page_title = "Analytics"
    page_description = "Explore system-wide youth, event, attendance, financial, and predictive insights."
    module_icon = "⌁"
    module_actions = (
        {"label": "Open analytics", "url": "/admin/analytics/metricsnapshot/"},
        {"label": "View analytics dashboard", "url": "/analytics/"},
        {"label": "Export dashboard CSV", "url": "/analytics/export/csv/"},
    )


class NotificationManagementView(SuperAdminModuleView):
    page_title = "Notifications"
    page_description = "Review in-app notifications and delivery information."
    module_icon = "♧"
    module_actions = ({"label": "Open notifications", "url": "/admin/notifications/notification/"},)
