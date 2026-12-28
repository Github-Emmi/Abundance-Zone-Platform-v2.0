from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.analytics.models import MetricSnapshot
from apps.analytics.services import dashboard_metrics
from apps.branches.models import Branch
from apps.finance.models import Payment, Pledge, Transaction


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

    @patch("apps.analytics.services.DailyBibleVerseService.get_today", return_value=None)
    def test_dashboard_metrics_calculates_monthly_profit_and_loss(self, _get_today):
        branch = Branch.objects.create(name="Analytics Test Branch", code="AN-TEST")
        pledge = Pledge.objects.create(
            user=self.admin,
            branch=branch,
            pledge_type=Pledge.PledgeType.PROJECT,
            amount=Decimal("50000.00"),
        )
        Payment.objects.create(pledge=pledge, amount=Decimal("30000.00"), paid_at=timezone.now())
        expense = Transaction.objects.create(
            branch=branch,
            transaction_type=Transaction.Type.EXPENSE,
            amount=Decimal("10000.00"),
            description="Test expense",
            recorded_by=self.admin,
            transaction_date=timezone.localdate(),
        )

        self.assertEqual(dashboard_metrics()["monthly_net_profit"], Decimal("20000.00"))

        expense.amount = Decimal("40000.00")
        expense.save(update_fields=["amount"])
        self.assertEqual(dashboard_metrics()["monthly_net_profit"], Decimal("-10000.00"))
