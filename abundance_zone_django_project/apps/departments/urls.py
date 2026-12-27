from django.urls import path

from .views import (
    DepartmentBranchDetailsView,
    DepartmentCreateView,
    DepartmentDashboardView,
    DepartmentDetailView,
    DepartmentStatusView,
    DepartmentUpdateView,
)

app_name = "departments"

urlpatterns = [
    path("", DepartmentDashboardView.as_view(), name="dashboard"),
    path("new/", DepartmentCreateView.as_view(), name="create"),
    path("branch-details/", DepartmentBranchDetailsView.as_view(), name="branch_details"),
    path("<int:pk>/", DepartmentDetailView.as_view(), name="detail"),
    path("<int:pk>/edit/", DepartmentUpdateView.as_view(), name="edit"),
    path("<int:pk>/status/", DepartmentStatusView.as_view(), name="status"),
]