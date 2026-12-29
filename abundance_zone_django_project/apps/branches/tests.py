from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.branches.models import Branch
from apps.departments.models import Department


class BranchDashboardTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.admin = user_model.objects.create_user(username="branches-admin", role="SUPER_ADMIN")
        self.member = user_model.objects.create_user(username="branches-member", role="YOUTH_MEMBER")
        self.branch = Branch.objects.create(name="Test Branch", code="TEST", address="12 Test Avenue")

    def test_super_admin_can_open_branch_dashboard(self):
        self.client.force_login(self.admin)
        response = self.client.get("/branches/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Open branches")
        self.assertContains(response, 'href="/admin/branches/branch/"')
        self.assertContains(response, "Test Branch")

    def test_non_super_admin_cannot_open_branch_routes(self):
        self.client.force_login(self.member)
        dashboard = self.client.get("/branches/")
        detail = self.client.get(f"/branches/{self.branch.pk}/")
        self.assertEqual(dashboard.status_code, 403)
        self.assertEqual(detail.status_code, 403)

    def test_branch_search_and_status_filter(self):
        Branch.objects.create(name="Inactive Branch", code="OFF", is_active=False)
        self.client.force_login(self.admin)
        response = self.client.get("/branches/", {"q": "Test", "status": "active"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Test Branch")
        self.assertNotContains(response, "Inactive Branch")

    def test_branch_detail_opens_for_super_admin(self):
        self.client.force_login(self.admin)
        response = self.client.get(f"/branches/{self.branch.pk}/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Branch profile")
        self.assertContains(response, "Open Django admin")

    def test_super_admin_can_create_edit_and_delete_empty_branch(self):
        self.client.force_login(self.admin)
        create = self.client.post("/branches/new/", {
            "name": "Created Branch",
            "code": "CREATED",
            "address": "100 Created Street",
            "coordinator": "",
            "is_active": "on",
        })
        created = Branch.objects.get(code="CREATED")
        self.assertEqual(create.status_code, 302)

        edit = self.client.post(f"/branches/{created.pk}/edit/", {
            "name": "Updated Branch",
            "code": "UPDATED",
            "address": "200 Updated Street",
            "coordinator": "",
            "is_active": "on",
        })
        self.assertEqual(edit.status_code, 302)
        created.refresh_from_db()
        self.assertEqual(created.name, "Updated Branch")

        delete = self.client.post(f"/branches/{created.pk}/delete/")
        self.assertEqual(delete.status_code, 302)
        self.assertFalse(Branch.objects.filter(pk=created.pk).exists())

    def test_delete_is_blocked_for_branch_with_dependencies(self):
        Department.objects.create(branch=self.branch, name="Choir", is_active=True)
        self.client.force_login(self.admin)
        response = self.client.post(f"/branches/{self.branch.pk}/delete/")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Branch.objects.filter(pk=self.branch.pk).exists())

    def test_django_branch_admin_has_enriched_columns(self):
        self.admin.is_staff = True
        self.admin.is_superuser = True
        self.admin.save(update_fields=["is_staff", "is_superuser"])
        self.client.force_login(self.admin)
        response = self.client.get("/admin/branches/branch/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Youths")
        self.assertContains(response, "Departments")
        self.assertContains(response, "Events")
