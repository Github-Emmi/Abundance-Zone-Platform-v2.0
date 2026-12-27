from django.urls import path

from .admin_views import (
    YouthArchiveView,
    YouthBulkArchiveView,
    YouthCreateView,
    YouthDetailView,
    YouthExportView,
    YouthImportView,
    YouthListView,
    YouthUpdateView,
)

app_name = "youths"

urlpatterns = [
    path("", YouthListView.as_view(), name="list"),
    path("new/", YouthCreateView.as_view(), name="create"),
    path("export.csv", YouthExportView.as_view(), name="export"),
    path("import/", YouthImportView.as_view(), name="import"),
    path("bulk/archive/", YouthBulkArchiveView.as_view(), name="bulk_archive"),
    path("<int:pk>/", YouthDetailView.as_view(), name="detail"),
    path("<int:pk>/edit/", YouthUpdateView.as_view(), name="edit"),
    path("<int:pk>/archive/", YouthArchiveView.as_view(), name="archive"),
]
