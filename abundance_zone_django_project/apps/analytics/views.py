import csv

from django.contrib.auth.decorators import login_required, user_passes_test
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render

from config.neon import neon_status

from .models import MetricSnapshot
from .services import dashboard_metrics


def is_super_admin(user):
    return user.is_authenticated and (user.is_superuser or getattr(user, "role", None) == "SUPER_ADMIN")


@login_required
@user_passes_test(is_super_admin)
def analytics_dashboard(request):
    months = min(max(int(request.GET.get("months", 6)), 1), 12)
    attendance_days = min(max(int(request.GET.get("days", 30)), 7), 90)
    context = dashboard_metrics(months, attendance_days)
    context.update({
        "page_title": "Analytics",
        "page_eyebrow": "Business intelligence",
        "page_description": "Explore youth, attendance, event, financial, and branch performance across the platform.",
        "report_months": months,
        "report_days": attendance_days,
        "metric_snapshots": MetricSnapshot.objects.all()[:12],
    })
    return render(request, "analytics/dashboard.html", context)


@login_required
@user_passes_test(is_super_admin)
def dashboard_partial(request):
    months = min(max(int(request.GET.get("months", 6)), 1), 12)
    attendance_days = min(max(int(request.GET.get("days", 30)), 7), 90)
    return render(request, "dashboards/partials/super_admin_metrics.html", dashboard_metrics(months, attendance_days))


@login_required
@user_passes_test(is_super_admin)
def refresh(request):
    return dashboard_partial(request)


@login_required
@user_passes_test(is_super_admin)
def export_csv(request):
    metrics = dashboard_metrics()
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="abundance-zone-dashboard.csv"'
    writer = csv.writer(response)
    writer.writerow(["Metric", "Value"])
    for key in ("total_youths", "active_events", "attendance_rate", "total_revenue", "total_branches", "total_departments"):
        writer.writerow([key, metrics[key]])
    writer.writerow([])
    writer.writerow(["Branch", "Youth", "Events", "Revenue"])
    for row in metrics["branch_comparison"]:
        writer.writerow([row["branch"], row["youth_count"], row["event_count"], row["revenue"]])
    return response


def neon_service_status(request):
    """Public view to check the status of the Neon service."""
    status = neon_status()
    return JsonResponse({"status": status})


def neon_health(request):
    return JsonResponse(neon_status())
