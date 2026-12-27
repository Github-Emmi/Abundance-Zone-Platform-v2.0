from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AnalyticsSummaryAPIView,
    AttendanceViewSet,
    BranchViewSet,
    CurrentUserAPIView,
    DepartmentViewSet,
    EventViewSet,
    NotificationViewSet,
    PaymentViewSet,
    PledgeViewSet,
    TransactionViewSet,
    YouthViewSet,
)

app_name = "api"

router = DefaultRouter()
router.register("branches", BranchViewSet, basename="branch")
router.register("departments", DepartmentViewSet, basename="department")
router.register("youths", YouthViewSet, basename="youth")
router.register("events", EventViewSet, basename="event")
router.register("attendance", AttendanceViewSet, basename="attendance")
router.register("pledges", PledgeViewSet, basename="pledge")
router.register("payments", PaymentViewSet, basename="payment")
router.register("transactions", TransactionViewSet, basename="transaction")
router.register("notifications", NotificationViewSet, basename="notification")

urlpatterns = [
    path("", include(router.urls)),
    path("auth/me/", CurrentUserAPIView.as_view(), name="current-user"),
    path("analytics/summary/", AnalyticsSummaryAPIView.as_view(), name="analytics-summary"),
]