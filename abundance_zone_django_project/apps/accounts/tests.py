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
