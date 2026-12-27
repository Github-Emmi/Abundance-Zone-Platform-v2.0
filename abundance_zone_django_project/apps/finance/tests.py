from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.branches.models import Branch
from apps.finance.models import Payment, Pledge, Transaction


class FinanceDashboardTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.admin = user_model.objects.create_user(username="finance-admin", role="SUPER_ADMIN")
        self.member = user_model.objects.create_user(username="finance-member", role="YOUTH_MEMBER")
        self.branch = Branch.objects.create(name="Main Branch", code="MAIN")

    def test_super_admin_can_open_finance_dashboard(self):
        self.client.force_login(self.admin)
        response = self.client.get("/finance/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Open pledges")
        self.assertContains(response, "Payments")
        self.assertContains(response, "Transactions")

    def test_non_super_admin_cannot_open_finance_routes(self):
        self.client.force_login(self.member)
        for route in ("/finance/", reverse("accounts:finance_payments"), reverse("accounts:finance_transactions")):
            response = self.client.get(route)
            self.assertEqual(response.status_code, 403)

    def test_payment_create_recalculates_pledge(self):
        pledge = Pledge.objects.create(
            user=self.admin,
            branch=self.branch,
            pledge_type=Pledge.PledgeType.MONTHLY,
            amount=10000,
            status=Pledge.Status.PLEDGED,
        )
        self.client.force_login(self.admin)
        response = self.client.post(reverse("accounts:finance_payment_create"), {
            "pledge": pledge.pk,
            "amount": "6000",
            "paid_at": timezone.now().strftime("%Y-%m-%dT%H:%M"),
            "verified_at": "",
            "notes": "Bank transfer",
        })
        self.assertEqual(response.status_code, 302)
        pledge.refresh_from_db()
        self.assertEqual(pledge.amount_paid, 6000)
        self.assertEqual(pledge.status, Pledge.Status.PARTIALLY_PAID)

    def test_admin_pledge_changelist_has_detail_columns(self):
        Pledge.objects.create(
            user=self.admin,
            branch=self.branch,
            pledge_type=Pledge.PledgeType.PROJECT,
            amount=5000,
            project="Community project",
            description="Annual project contribution",
        )
        self.admin.is_staff = True
        self.admin.is_superuser = True
        self.admin.save(update_fields=["is_staff", "is_superuser"])
        self.client.force_login(self.admin)
        response = self.client.get(reverse("admin:finance_pledge_changelist"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Pledge holder")
        self.assertContains(response, "Amount paid")

    def test_transaction_create(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse("accounts:finance_transaction_create"), {
            "branch": self.branch.pk,
            "transaction_type": Transaction.Type.INCOME,
            "amount": "2500",
            "description": "Regional offering",
            "recorded_by": self.admin.pk,
            "transaction_date": timezone.now().date().isoformat(),
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Transaction.objects.filter(description="Regional offering").exists())
