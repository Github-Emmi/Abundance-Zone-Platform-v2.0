import re
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.branches.models import Branch
from apps.departments.models import Department
from .models import User


class SuperAdminDashboardLayoutTests(TestCase):
	@patch("apps.analytics.services.DailyBibleVerseService.get_today", return_value=None)
	def test_growth_chart_uses_deferred_initializer_and_header_has_no_page_title(self, _get_today):
		user = get_user_model().objects.create_user(username="dashboard-admin", role="SUPER_ADMIN")
		self.client.force_login(user)

		response = self.client.get("/dashboard/super-admin/")

		self.assertEqual(response.status_code, 200)
		self.assertContains(response, 'id="youthGrowthChart"', count=1)
		content = response.content.decode()
		chart_library_position = content.index("chart.umd.min.js")
		chart_initializer_position = content.index("admin-dashboard.js")
		self.assertLess(chart_library_position, chart_initializer_position)
		self.assertIn('<script defer src="https://cdn.jsdelivr.net/npm/chart.js', content)
		self.assertNotIn("const youthData", content)
		header_match = re.search(r'<header[^>]*role="banner"[^>]*>(.*?)</header>', content, re.DOTALL)
		if header_match is None:
			self.fail("Admin header was not found")
		self.assertNotIn("Super Admin Dashboard", header_match.group(1))


class LoginExperienceTests(TestCase):
	def test_sign_in_page_renders_role_aware_form_and_ambient_background(self):
		response = self.client.get("/")

		self.assertEqual(response.status_code, 200)
		self.assertContains(response, "Sign in to continue")
		self.assertContains(response, 'name="username"')
		self.assertContains(response, 'name="password"')
		self.assertContains(response, "login-background.js")
		self.assertContains(response, "csrfmiddlewaretoken")

	def test_invalid_credentials_show_generic_accessible_error(self):
		response = self.client.post("/", {"username": "unknown-user", "password": "invalid"})

		self.assertEqual(response.status_code, 200)
		self.assertContains(response, "We couldn’t sign you in with those details.")
		self.assertContains(response, 'role="alert"')
		self.assertNotContains(response, 'value="invalid"')

	def test_super_admin_sign_in_keeps_existing_role_redirect(self):
		user = get_user_model().objects.create_user(
			username="login-super-admin",
			password="valid-test-password",
			role="SUPER_ADMIN",
		)

		response = self.client.post("/", {"username": user.username, "password": "valid-test-password"})

		self.assertRedirects(response, "/dashboard/super-admin/", fetch_redirect_response=False)


class SuperAdminAccountManagementTests(TestCase):
	def setUp(self):
		user_model = get_user_model()
		self.admin = user_model.objects.create_user(username="users-admin", role="SUPER_ADMIN")
		self.member = user_model.objects.create_user(username="users-member", role="YOUTH_MEMBER")
		self.coordinator = user_model.objects.create_user(username="users-coordinator", role="BRANCH_COORDINATOR")
		self.branch = Branch.objects.create(name="Users Test Branch", code="UTB")
		self.department = Department.objects.create(branch=self.branch, name="Users Test Choir")

	def test_header_has_theme_controls_without_account_links(self):
		self.client.force_login(self.admin)
		response = self.client.get(reverse("accounts:settings"))

		self.assertEqual(response.status_code, 200)
		self.assertNotContains(response, 'Account profile')
		self.assertNotContains(response, 'href="/settings/">Settings</a>')
		self.assertContains(response, 'data-theme-toggle')
		self.assertContains(response, 'role="switch"')
		self.assertContains(response, 'data-theme-system')

	def test_account_pages_are_super_admin_only(self):
		self.client.force_login(self.member)
		for url in (reverse("accounts:users"), reverse("accounts:user_create"), reverse("accounts:settings")):
			self.assertEqual(self.client.get(url).status_code, 403)
			self.assertEqual(self.client.post(url).status_code, 403)

	def test_user_list_filters_and_htmx_partial(self):
		self.client.force_login(self.admin)
		response = self.client.get(reverse("accounts:users"), {"q": "users-member", "role": "YOUTH_MEMBER"})
		self.assertEqual(response.status_code, 200)
		self.assertContains(response, "users-member")
		self.assertNotContains(response, "users-coordinator")

		partial = self.client.get(reverse("accounts:users"), HTTP_HX_REQUEST="true")
		self.assertEqual(partial.status_code, 200)
		self.assertContains(partial, "Users and roles")
		self.assertNotContains(partial, "Account summary")

	def test_create_coordinator_assigns_branch_and_audits_without_password(self):
		self.client.force_login(self.admin)
		password = "StrongTestPassword!482"
		response = self.client.post(reverse("accounts:user_create"), {
			"username": "created-coordinator",
			"first_name": "Casey",
			"last_name": "Coordinator",
			"email": "casey@example.test",
			"phone": "+2348000000000",
			"role": "BRANCH_COORDINATOR",
			"branch": self.branch.pk,
			"department": "",
			"password1": password,
			"password2": password,
		})

		self.assertRedirects(response, reverse("accounts:users"), fetch_redirect_response=False)
		user = User.objects.get(username="created-coordinator")
		self.branch.refresh_from_db()
		self.assertEqual(user.branch, self.branch)
		self.assertEqual(self.branch.coordinator, user)
		self.assertTrue(user.check_password(password))
		from django.contrib.admin.models import LogEntry

		entry = LogEntry.objects.filter(user=self.admin).latest("action_time")
		self.assertIn('"action": "created"', entry.change_message)
		self.assertNotIn(password, entry.change_message)

	def test_department_leader_must_match_branch_and_single_assignment(self):
		self.department.leader = self.coordinator
		self.department.save(update_fields=["leader"])
		self.client.force_login(self.admin)
		response = self.client.post(reverse("accounts:user_edit", args=[self.member.pk]), {
			"username": self.member.username,
			"first_name": "",
			"last_name": "",
			"email": "",
			"phone": "",
			"role": "DEPARTMENT_LEADER",
			"branch": self.branch.pk,
			"department": self.department.pk,
		})

		self.assertEqual(response.status_code, 200)
		self.assertContains(response, "This department already has a leader assigned.")
		self.member.refresh_from_db()
		self.assertEqual(User.objects.get(pk=self.member.pk).role, "YOUTH_MEMBER")

	def test_last_super_admin_and_self_cannot_be_deactivated(self):
		self.client.force_login(self.admin)
		response = self.client.post(reverse("accounts:user_toggle_active", args=[self.admin.pk]))
		self.assertRedirects(response, reverse("accounts:users"), fetch_redirect_response=False)
		self.admin.refresh_from_db()
		self.assertTrue(self.admin.is_active)

		second_admin = get_user_model().objects.create_user(username="users-admin-two", role="SUPER_ADMIN")
		response = self.client.post(reverse("accounts:user_toggle_active", args=[self.admin.pk]))
		self.assertRedirects(response, reverse("accounts:users"), fetch_redirect_response=False)
		self.admin.refresh_from_db()
		self.assertTrue(self.admin.is_active)
		self.assertTrue(second_admin.is_active)

	def test_coordinator_cannot_be_deactivated_until_reassigned(self):
		User.objects.filter(pk=self.coordinator.pk).update(branch=self.branch)
		self.branch.coordinator = self.coordinator
		self.branch.save(update_fields=["coordinator"])
		self.client.force_login(self.admin)

		response = self.client.post(reverse("accounts:user_toggle_active", args=[self.coordinator.pk]))

		self.assertRedirects(response, reverse("accounts:users"), fetch_redirect_response=False)
		self.coordinator.refresh_from_db()
		self.assertTrue(self.coordinator.is_active)

	def test_django_superuser_cannot_be_edited_from_user_manager(self):
		django_admin = User.objects.create_superuser(
			username="managed-superuser",
			email="managed-superuser@example.test",
			password="SuperuserPassword!482",
		)
		self.client.force_login(self.admin)

		response = self.client.get(reverse("accounts:user_edit", args=[django_admin.pk]))

		self.assertRedirects(response, reverse("accounts:users"), fetch_redirect_response=False)

	def test_personal_profile_and_password_change_keep_session(self):
		self.admin.set_password("CurrentPassword!482")
		self.admin.save(update_fields=["password"])
		self.client.force_login(self.admin)
		profile_response = self.client.post(reverse("accounts:settings"), {
			"action": "profile",
			"first_name": "Aghason",
			"last_name": "Emmanuel",
			"phone": "+2348111111111",
		})
		self.assertRedirects(profile_response, reverse("accounts:settings"), fetch_redirect_response=False)
		self.admin.refresh_from_db()
		self.assertEqual(self.admin.get_full_name(), "Aghason Emmanuel")

		password_response = self.client.post(reverse("accounts:settings"), {
			"action": "password",
			"old_password": "CurrentPassword!482",
			"new_password1": "DifferentPassword!729",
			"new_password2": "DifferentPassword!729",
		})
		self.assertRedirects(password_response, reverse("accounts:settings"), fetch_redirect_response=False)
		self.assertTrue(self.client.session.get("_auth_user_id"))
		self.admin.refresh_from_db()
		self.assertTrue(self.admin.check_password("DifferentPassword!729"))

	def test_authenticated_super_admin_is_redirected_away_from_sign_in(self):
		user = get_user_model().objects.create_user(username="already-signed-in", role="SUPER_ADMIN")
		self.client.force_login(user)

		response = self.client.get("/")

		self.assertRedirects(response, "/dashboard/super-admin/", fetch_redirect_response=False)
