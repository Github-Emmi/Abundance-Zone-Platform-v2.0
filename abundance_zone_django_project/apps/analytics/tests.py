from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.analytics.models import MetricSnapshot


class AnalyticsDashboardTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.admin = user_model.objects.create_user(username="analytics-admin", role="SUPER_ADMIN")
        self.member = user_model.objects.create_user(username="analytics-member", role="YOUTH_MEMBER")

    def test_super_admin_can_open_analytics_dashboard(self):
        self.client.force_login(self.admin)
        response = self.client.get("/analytics/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Open analytics")
        self.assertContains(response, "Export")

    def test_non_super_admin_cannot_open_analytics_routes(self):
        self.client.force_login(self.member)
        for route in ("/analytics/", reverse("analytics:dashboard_partial"), reverse("analytics:export_csv")):
            response = self.client.get(route)
            self.assertIn(response.status_code, (403, 302))

    def test_analytics_admin_changelist_is_registered_and_detailed(self):
        MetricSnapshot.objects.create(name="branch_attendance", value="87.5000", dimensions={"branch": "Oke-Afa 2", "period_days": 30})
        self.admin.is_staff = True
        self.admin.is_superuser = True
        self.admin.save(update_fields=["is_staff", "is_superuser"])
        self.client.force_login(self.admin)
        response = self.client.get(reverse("admin:analytics_metricsnapshot_changelist"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Analytics")
        self.assertContains(response, "Dimensions")

    def test_csv_export_returns_attachment(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("analytics:export_csv"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv")
        self.assertIn("attachment", response["Content-Disposition"])
