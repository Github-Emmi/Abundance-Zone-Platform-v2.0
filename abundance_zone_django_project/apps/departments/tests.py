from unittest.mock import patch

from django.db import IntegrityError, connection
from django.db.models.deletion import ProtectedError
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.accounts.models import User
from apps.branches.models import Branch
from apps.youths.models import Youth

from .forms import DepartmentForm
from .models import Department


class DepartmentFormTests(TestCase):
	def setUp(self):
		self.branch = Branch.objects.create(name="Central", code="CTR")
		self.other_branch = Branch.objects.create(name="North", code="NTH")
		self.existing_department = Department.objects.create(branch=self.branch, name="Existing Department")
		self.leader = User.objects.create_user(
			username="central-leader",
			password="test-password",
			role=User.Role.DEPARTMENT_LEADER,
			branch=self.branch,
		)
		self.youth_user = User.objects.create_user(
			username="central-youth",
			password="test-password",
			role=User.Role.YOUTH_MEMBER,
			branch=self.branch,
			department=self.existing_department,
		)
		self.youth = Youth.objects.create(
			user=self.youth_user,
			branch=self.branch,
			department=self.existing_department,
		)

	def form_data(self, **overrides):
		data = {
			"name": "Youth Ministry",
			"description": "",
			"branch": self.branch.pk,
			"leader": "",
			"is_active": "on",
		}
		data.update(overrides)
		return data

	def test_create_normalizes_name_and_promotes_selected_branch_youth(self):
		form = DepartmentForm(self.form_data(name="  Youth   Ministry ", leader_youth=self.youth.pk))

		self.assertTrue(form.is_valid(), form.errors)
		department = form.save()

		self.assertEqual(department.name, "Youth Ministry")
		self.assertEqual(department.leader, self.youth_user)
		self.youth.refresh_from_db()
		self.assertEqual(self.youth.department, department)
		self.youth_user.refresh_from_db()
		self.assertEqual(self.youth_user.department, department)
		self.assertEqual(self.youth_user.role, User.Role.DEPARTMENT_LEADER)
		self.youth.save()
		self.youth_user.refresh_from_db()
		self.assertEqual(self.youth_user.role, User.Role.DEPARTMENT_LEADER)

	def test_create_rejects_youth_from_another_branch(self):
		other_department = Department.objects.create(branch=self.other_branch, name="North Department")
		other_user = User.objects.create_user(
			username="north-youth",
			role=User.Role.YOUTH_MEMBER,
			branch=self.other_branch,
			department=other_department,
		)
		other_youth = Youth.objects.create(
			user=other_user,
			branch=self.other_branch,
			department=other_department,
		)
		form = DepartmentForm(self.form_data(leader_youth=other_youth.pk))

		self.assertFalse(form.is_valid())
		self.assertIn("leader_youth", form.errors)

	def test_create_rejects_inactive_youth_user(self):
		self.youth_user.is_active = False
		self.youth_user.save(update_fields=["is_active"])
		form = DepartmentForm(self.form_data(leader_youth=self.youth.pk))

		self.assertFalse(form.is_valid())
		self.assertIn("leader_youth", form.errors)

	def test_rejects_duplicate_name_in_same_branch(self):
		Department.objects.create(branch=self.branch, name="Youth Ministry")
		form = DepartmentForm(self.form_data())

		self.assertFalse(form.is_valid())

	def test_allows_same_name_in_different_branch(self):
		Department.objects.create(branch=self.branch, name="Youth Ministry")
		form = DepartmentForm(self.form_data(branch=self.other_branch.pk))

		self.assertTrue(form.is_valid(), form.errors)


class DepartmentDashboardTests(TestCase):
	def setUp(self):
		self.branch = Branch.objects.create(name="Central", code="CTR")
		self.department = Department.objects.create(branch=self.branch, name="Youth Ministry")
		self.super_admin = User.objects.create_user(
			username="super-admin",
			password="test-password",
			role=User.Role.SUPER_ADMIN,
		)
		self.coordinator = User.objects.create_user(
			username="coordinator",
			password="test-password",
			role=User.Role.BRANCH_COORDINATOR,
			branch=self.branch,
		)
		self.branch.coordinator = self.coordinator
		self.branch.save(update_fields=["coordinator"])

	def test_dashboard_redirects_anonymous_users_to_login(self):
		response = self.client.get("/departments/")

		self.assertEqual(response.status_code, 302)

	def test_anonymous_users_cannot_open_department_forms_or_mutate_status(self):
		requests = (
			("get", f"/departments/{self.department.pk}/"),
			("get", "/departments/new/"),
			("get", f"/departments/{self.department.pk}/edit/"),
			("post", f"/departments/{self.department.pk}/status/"),
		)

		for method, url in requests:
			response = getattr(self.client, method)(url, {"status": "inactive"})
			self.assertEqual(response.status_code, 302, f"{method.upper()} {url} did not require login")

	def test_dashboard_rejects_non_super_admin(self):
		self.client.force_login(self.coordinator)

		response = self.client.get("/departments/")

		self.assertEqual(response.status_code, 403)

	def test_coordinator_can_open_create_and_same_branch_edit_forms(self):
		self.client.force_login(self.coordinator)
		create_response = self.client.get("/departments/new/")
		self.assertEqual(create_response.status_code, 200)
		self.assertContains(create_response, 'href="/departments/new/"')
		self.assertEqual(list(create_response.context["form"].fields["branch"].queryset), [self.branch])
		edit_response = self.client.get(f"/departments/{self.department.pk}/edit/")
		self.assertEqual(edit_response.status_code, 200)
		self.assertEqual(list(edit_response.context["form"].fields["branch"].queryset), [self.branch])

		protected_requests = (
			("get", f"/departments/{self.department.pk}/"),
			("post", f"/departments/{self.department.pk}/status/"),
		)

		for method, url in protected_requests:
			response = getattr(self.client, method)(url, {"status": "inactive"})
			self.assertEqual(response.status_code, 403, f"{method.upper()} {url} was not denied")

	def test_coordinator_cannot_edit_department_in_another_branch(self):
		other_branch = Branch.objects.create(name="South", code="STH")
		other_department = Department.objects.create(branch=other_branch, name="South Department")
		self.client.force_login(self.coordinator)

		response = self.client.get(f"/departments/{other_department.pk}/edit/")

		self.assertEqual(response.status_code, 404)

	def test_coordinator_cannot_move_department_outside_their_branch(self):
		other_branch = Branch.objects.create(name="South", code="STH")
		self.client.force_login(self.coordinator)

		response = self.client.post(f"/departments/{self.department.pk}/edit/", {
			"name": "Moved Department",
			"branch": other_branch.pk,
			"leader_youth": "",
		})

		self.assertEqual(response.status_code, 200)
		self.assertIn("branch", response.context["form"].errors)
		self.department.refresh_from_db()
		self.assertEqual(self.department.branch, self.branch)

	def test_coordinator_can_save_edit_and_stays_on_authorized_edit_page(self):
		self.client.force_login(self.coordinator)

		response = self.client.post(f"/departments/{self.department.pk}/edit/", {
			"name": "Updated Ministry",
			"description": "Updated by coordinator",
			"branch": self.branch.pk,
			"leader_youth": "",
			"is_active": "on",
		})

		self.assertRedirects(
			response,
			f"/departments/{self.department.pk}/edit/",
			fetch_redirect_response=False,
		)
		self.department.refresh_from_db()
		self.assertEqual(self.department.name, "Updated Ministry")

	def test_coordinator_can_create_only_in_their_branch(self):
		self.client.force_login(self.coordinator)
		user = User.objects.create_user(
			username="branch-youth",
			role=User.Role.YOUTH_MEMBER,
			branch=self.branch,
			department=self.department,
		)
		Youth.objects.create(user=user, branch=self.branch, department=self.department)
		response = self.client.post("/departments/new/", {
			"name": "Coordinator Department",
			"branch": self.branch.pk,
			"leader_youth": Youth.objects.get(user=user).pk,
		})
		self.assertRedirects(response, "/departments/new/", fetch_redirect_response=False)
		self.assertTrue(Department.objects.filter(branch=self.branch, name="Coordinator Department").exists())

		response = self.client.post("/departments/new/", {
			"name": "Out of Scope Department",
			"branch": self.branch.pk + 100,
		})
		self.assertEqual(response.status_code, 200)
		self.assertFalse(Department.objects.filter(name="Out of Scope Department").exists())

	def test_branch_details_partial_displays_coordinator_and_branch_youth(self):
		self.client.force_login(self.super_admin)
		self.coordinator.first_name = "Central Coordinator"
		self.coordinator.save(update_fields=["first_name"])
		youth_user = User.objects.create_user(
			username="central-youth",
			role=User.Role.YOUTH_MEMBER,
			branch=self.branch,
			department=self.department,
		)
		Youth.objects.create(user=youth_user, branch=self.branch, department=self.department)

		response = self.client.get("/departments/branch-details/", {"branch": self.branch.pk})

		self.assertContains(response, "Central Coordinator")
		self.assertContains(response, "central-youth")
		self.assertNotContains(response, "north-youth")

	def test_super_admin_can_render_dashboard_and_admin_link(self):
		self.client.force_login(self.super_admin)

		response = self.client.get("/departments/")

		self.assertEqual(response.status_code, 200)
		self.assertContains(response, "Open Departments")
		self.assertContains(response, "/admin/departments/department/")
		self.assertContains(response, "Youth Ministry")
		self.assertContains(response, "Manage notifications")
		self.assertNotContains(response, 'href="/notifications/"')

	def test_htmx_dashboard_request_returns_only_results_partial(self):
		self.client.force_login(self.super_admin)

		response = self.client.get("/departments/", HTTP_HX_REQUEST="true")

		self.assertEqual(response.status_code, 200)
		self.assertContains(response, "Youth Ministry")
		self.assertNotContains(response, "Open Departments")

	def test_dashboard_filters_by_branch_and_status(self):
		other_department = Department.objects.create(
			branch=self.branch,
			name="Inactive Department",
			is_active=False,
		)
		self.client.force_login(self.super_admin)

		response = self.client.get(
			"/departments/",
			{"branch": self.branch.pk, "status": "inactive", "q": "Inactive"},
		)

		self.assertContains(response, other_department.name)
		self.assertNotContains(response, self.department.name)

	def test_dashboard_shows_empty_search_state(self):
		self.client.force_login(self.super_admin)

		response = self.client.get("/departments/", {"q": "No matching department"})

		self.assertContains(response, "No departments match these filters.")

	def test_dashboard_paginates_results(self):
		for index in range(21):
			Department.objects.create(branch=self.branch, name=f"Page Department {index:02}")
		self.client.force_login(self.super_admin)

		response = self.client.get("/departments/", {"page": "2"})

		self.assertEqual(response.status_code, 200)
		self.assertEqual(response.context["page_obj"].number, 2)

	def test_department_list_query_count_does_not_grow_with_rows(self):
		self.client.force_login(self.super_admin)
		with CaptureQueriesContext(connection) as small_result_queries:
			self.client.get("/departments/")

		for index in range(6):
			Department.objects.create(branch=self.branch, name=f"Department {index}")

		with CaptureQueriesContext(connection) as larger_result_queries:
			self.client.get("/departments/")

		self.assertEqual(len(small_result_queries), len(larger_result_queries))

	def test_create_department_normalizes_name(self):
		self.client.force_login(self.super_admin)

		response = self.client.post("/departments/new/", {
			"name": "  New   Ministry ",
			"description": "New department",
			"branch": self.branch.pk,
			"leader": "",
			"is_active": "on",
		})

		self.assertRedirects(response, "/departments/", fetch_redirect_response=False)
		self.assertTrue(Department.objects.filter(branch=self.branch, name="New Ministry").exists())

	def test_duplicate_create_returns_field_errors(self):
		self.client.force_login(self.super_admin)

		response = self.client.post("/departments/new/", {
			"name": self.department.name,
			"description": "",
			"branch": self.branch.pk,
			"leader": "",
			"is_active": "on",
		})

		self.assertEqual(response.status_code, 200)
		self.assertTrue(response.context["form"].errors)

	def test_create_handles_database_uniqueness_race(self):
		self.client.force_login(self.super_admin)

		with patch.object(Department, "save", side_effect=IntegrityError):
			response = self.client.post("/departments/new/", {
				"name": "Concurrent Ministry",
				"description": "",
				"branch": self.branch.pk,
				"leader": "",
				"is_active": "on",
			})

		self.assertEqual(response.status_code, 200)
		self.assertIn("name", response.context["form"].errors)

	def test_edit_rejects_youth_leader_from_new_department_branch(self):
		other_branch = Branch.objects.create(name="South", code="STH")
		youth_user = User.objects.create_user(
			username="central-youth",
			password="test-password",
			role=User.Role.YOUTH_MEMBER,
			branch=self.branch,
			department=self.department,
		)
		Youth.objects.create(user=youth_user, branch=self.branch, department=self.department)
		self.client.force_login(self.super_admin)

		response = self.client.post(f"/departments/{self.department.pk}/edit/", {
			"name": self.department.name,
			"description": "",
			"branch": other_branch.pk,
			"leader_youth": Youth.objects.get(user=youth_user).pk,
			"is_active": "on",
		})

		self.assertEqual(response.status_code, 200)
		self.assertIn("leader_youth", response.context["form"].errors)
		self.assertNotIn("branch", response.context["form"].errors)
		self.department.refresh_from_db()
		self.assertEqual(self.department.branch, self.branch)

	def test_mutations_require_csrf_token(self):
		csrf_client = Client(enforce_csrf_checks=True)
		csrf_client.force_login(self.super_admin)
		csrf_client.get("/departments/new/")
		csrf_client.get(f"/departments/{self.department.pk}/edit/")
		csrf_client.get(f"/departments/{self.department.pk}/")

		mutations = (
			("/departments/new/", {"name": "No CSRF", "branch": self.branch.pk}),
			(f"/departments/{self.department.pk}/edit/", {"name": "No CSRF", "branch": self.branch.pk}),
			(f"/departments/{self.department.pk}/status/", {"status": "inactive"}),
		)
		for url, data in mutations:
			with self.subTest(url=url):
				self.assertEqual(csrf_client.post(url, data).status_code, 403)

	def test_legacy_named_route_keeps_the_canonical_department_url(self):
		self.client.force_login(self.super_admin)
		url = reverse("accounts:admin_departments")

		self.assertEqual(url, "/departments/")
		self.assertEqual(self.client.get(url).status_code, 200)

	def test_super_admin_can_open_department_admin(self):
		self.client.force_login(self.super_admin)

		response = self.client.get("/admin/departments/department/")

		self.assertEqual(response.status_code, 200)

	def test_super_admin_can_deactivate_department_with_post(self):
		self.client.force_login(self.super_admin)

		response = self.client.post(
			f"/departments/{self.department.pk}/status/",
			{"status": "inactive"},
		)

		self.department.refresh_from_db()
		self.assertRedirects(response, "/departments/", fetch_redirect_response=False)
		self.assertFalse(self.department.is_active)

		response = self.client.post(
			f"/departments/{self.department.pk}/status/",
			{"status": "active"},
		)

		self.department.refresh_from_db()
		self.assertRedirects(response, "/departments/", fetch_redirect_response=False)
		self.assertTrue(self.department.is_active)

	def test_assigned_youth_protects_department_from_hard_delete(self):
		youth_user = User.objects.create_user(
			username="assigned-youth",
			role=User.Role.YOUTH_MEMBER,
			branch=self.branch,
			department=self.department,
		)
		Youth.objects.create(
			user=youth_user,
			branch=self.branch,
			department=self.department,
			status=Youth.Status.ACTIVE,
		)

		with self.assertRaises(ProtectedError):
			self.department.delete()
		self.assertTrue(Department.objects.filter(pk=self.department.pk).exists())
