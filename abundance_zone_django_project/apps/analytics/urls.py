from django.urls import path

from .views import analytics_dashboard, dashboard_partial, export_csv, neon_health, refresh

app_name = "analytics"

urlpatterns = [
    path("", analytics_dashboard, name="dashboard"),
    path("dashboard/partial/", dashboard_partial, name="dashboard_partial"),
    path("dashboard/refresh/", refresh, name="refresh"),
    path("export/csv/", export_csv, name="export_csv"),
    path("neon/health/", neon_health, name="neon_health"),
]
