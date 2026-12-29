import re
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase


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
		self.assertIsNotNone(header_match)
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

	def test_authenticated_super_admin_is_redirected_away_from_sign_in(self):
		user = get_user_model().objects.create_user(username="already-signed-in", role="SUPER_ADMIN")
		self.client.force_login(user)

		response = self.client.get("/")

		self.assertRedirects(response, "/dashboard/super-admin/", fetch_redirect_response=False)
