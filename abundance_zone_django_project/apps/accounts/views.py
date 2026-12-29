from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.shortcuts import redirect, render

from apps.analytics.services import dashboard_metrics
from apps.weather.services import WeatherstackWeatherService

from .decorators import role_required


ROLE_DASHBOARD_NAMES = {
    "SUPER_ADMIN": "accounts:dashboard_super_admin",
    "BRANCH_COORDINATOR": "accounts:dashboard_coordinator",
    "DEPARTMENT_LEADER": "accounts:dashboard_department_leader",
    "YOUTH_MEMBER": "accounts:dashboard_youth_member",
}


def effective_role(user):
    if user.is_superuser or user.role == user.Role.SUPER_ADMIN:
        return "SUPER_ADMIN"
    return user.role


class Login(LoginView):
    template_name = "accounts/login.html"
    redirect_authenticated_user = True

    def get_success_url(self):
        role = effective_role(self.request.user)
        return redirect_to_role_dashboard(role)


def redirect_to_role_dashboard(role):
    from django.urls import reverse

    name = ROLE_DASHBOARD_NAMES.get(role, "accounts:dashboard_youth_member")
    return reverse(name)


@login_required
def dashboard(request):
    return redirect(redirect_to_role_dashboard(effective_role(request.user)))


@login_required
@role_required("SUPER_ADMIN")
def super_admin_dashboard(request):
    context = dashboard_metrics()
    context["weather"] = WeatherstackWeatherService().get_current_weather(request)
    context["page_title"] = "Dashboard"
    return render(request, "dashboards/super_admin.html", context)


@login_required
@role_required("BRANCH_COORDINATOR")
def coordinator_dashboard(request):
    return render(request, "dashboards/coordinator.html")


@login_required
@role_required("DEPARTMENT_LEADER")
def department_leader_dashboard(request):
    return render(request, "dashboards/department_leader.html")


@login_required
@role_required("YOUTH_MEMBER")
def youth_member_dashboard(request):
    return render(request, "dashboards/youth_member.html")


@login_required
def sign_out(request):
    logout(request)
    return redirect("accounts:login")
