from django.urls import path

from .views import BranchCreateView, BranchDashboardView, BranchDeleteView, BranchDetailView, BranchUpdateView

app_name = "branches"

urlpatterns = [
    path("", BranchDashboardView.as_view(), name="dashboard"),
    path("new/", BranchCreateView.as_view(), name="create"),
    path("<int:pk>/", BranchDetailView.as_view(), name="detail"),
    path("<int:pk>/edit/", BranchUpdateView.as_view(), name="edit"),
    path("<int:pk>/delete/", BranchDeleteView.as_view(), name="delete"),
]
