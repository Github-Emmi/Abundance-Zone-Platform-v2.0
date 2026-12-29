from django.urls import path

from apps.attendance.views import (
    AttendanceBulkRecordView,
    AttendanceBulkUpdateView,
    AttendanceDashboardView,
    AttendanceDeleteView,
    AttendanceExportView,
    AttendanceRecordFormView,
)
from apps.departments.views import DepartmentDashboardView
from apps.finance.views import (
    PaymentCreateView,
    PaymentDeleteView,
    PaymentListView,
    PaymentUpdateView,
    TransactionCreateView,
    TransactionDeleteView,
    TransactionListView,
    TransactionUpdateView,
)

from .admin_views import (
    AnalyticsManagementView,
    BranchManagementView,
    EventManagementView,
    FinanceManagementView,
    NotificationManagementView,
    YouthManagementView,
)
from .views import (
    Login,
    coordinator_dashboard,
    dashboard,
    department_leader_dashboard,
    sign_out,
    super_admin_dashboard,
    youth_member_dashboard,
)
from .management_views import personal_settings, user_management_form, user_management_list, user_toggle_active

app_name = "accounts"

urlpatterns = [
    path("finance/", FinanceManagementView.as_view(), name="finance"),
    path("", Login.as_view(), name="login"),
    path("logout/", sign_out, name="logout"),
    path("users/", user_management_list, name="users"),
    path("users/new/", user_management_form, name="user_create"),
    path("users/<int:pk>/edit/", user_management_form, name="user_edit"),
    path("users/<int:pk>/toggle-active/", user_toggle_active, name="user_toggle_active"),
    path("settings/", personal_settings, name="settings"),
    path("dashboard/", dashboard, name="dashboard"),
    path("dashboard/super-admin/", super_admin_dashboard, name="dashboard_super_admin"),
    path("dashboard/coordinator/", coordinator_dashboard, name="dashboard_coordinator"),
    path("dashboard/department-leader/", department_leader_dashboard, name="dashboard_department_leader"),
    path("dashboard/youth-member/", youth_member_dashboard, name="dashboard_youth_member"),
    path("youths/", YouthManagementView.as_view(), name="admin_youths"),
    path("events/", EventManagementView.as_view(), name="admin_events"),
    path("attendance/", AttendanceDashboardView.as_view(), name="admin_attendance"),
    path("attendance/records/new/", AttendanceRecordFormView.as_view(), name="attendance_create"),
    path("attendance/records/bulk/", AttendanceBulkRecordView.as_view(), name="attendance_bulk_record"),
    path("attendance/records/<int:pk>/edit/", AttendanceRecordFormView.as_view(), name="attendance_edit"),
    path("attendance/records/<int:pk>/delete/", AttendanceDeleteView.as_view(), name="attendance_delete"),
    path("attendance/records/bulk-update/", AttendanceBulkUpdateView.as_view(), name="attendance_bulk_update"),
    path("attendance/export.csv", AttendanceExportView.as_view(), name="attendance_export"),
    path("finance/", FinanceManagementView.as_view(), name="admin_finance"),
    path("finance/payments/", PaymentListView.as_view(), name="finance_payments"),
    path("finance/payments/new/", PaymentCreateView.as_view(), name="finance_payment_create"),
    path("finance/payments/<int:pk>/edit/", PaymentUpdateView.as_view(), name="finance_payment_edit"),
    path("finance/payments/<int:pk>/delete/", PaymentDeleteView.as_view(), name="finance_payment_delete"),
    path("finance/transactions/", TransactionListView.as_view(), name="finance_transactions"),
    path("finance/transactions/new/", TransactionCreateView.as_view(), name="finance_transaction_create"),
    path("finance/transactions/<int:pk>/edit/", TransactionUpdateView.as_view(), name="finance_transaction_edit"),
    path("finance/transactions/<int:pk>/delete/", TransactionDeleteView.as_view(), name="finance_transaction_delete"),
    path("analytics/", AnalyticsManagementView.as_view(), name="admin_analytics"),
    path("branches/", BranchManagementView.as_view(), name="admin_branches"),
    path("departments/", DepartmentDashboardView.as_view(), name="admin_departments"),
    path("notifications/", NotificationManagementView.as_view(), name="admin_notifications"),
]
