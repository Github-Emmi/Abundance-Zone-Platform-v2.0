import json
from unittest.mock import Mock, patch

from django.template.loader import render_to_string
from django.test import RequestFactory, TestCase, override_settings
from django.utils import timezone

from .models import WeatherApiUsage, WeatherSnapshot
from .services import WeatherstackWeatherService


class WeatherstackWeatherServiceTests(TestCase):
    def setUp(self):
        self.service = WeatherstackWeatherService()
        self.factory = RequestFactory()
        self.response = {
            "location": {"name": "Lagos", "region": "Lagos", "country": "Nigeria", "localtime": "2026-12-29 12:00"},
            "current": {
                "temperature": 30,
                "feelslike": 34,
                "weather_descriptions": ["Partly cloudy"],
                "weather_icons": ["https://example.test/weather.png"],
                "humidity": 72,
                "wind_speed": 11,
                "wind_dir": "SW",
            },
        }

    def test_widget_renders_a_fallback_when_weather_is_unavailable(self):
        html = render_to_string("dashboards/partials/weather_widget.html", {"weather": None})

        self.assertIn("Lagos", html)
        self.assertIn("Live conditions unavailable", html)

    def mock_response(self):
        response = Mock()
        response.status = 200
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        response.read.return_value = json.dumps(self.response).encode("utf-8")
        return response

    @override_settings(WEATHERSTACK_TRUST_PROXY_HEADERS=True)
    def test_trusted_proxy_uses_first_forwarded_client_ip(self):
        request = self.factory.get(
            "/dashboard/super-admin/",
            REMOTE_ADDR="10.0.0.4",
            HTTP_X_FORWARDED_FOR="8.8.8.8, 10.0.0.3",
        )

        self.assertEqual(self.service.get_user_ip(request), "8.8.8.8")

    @override_settings(WEATHERSTACK_API_KEY="test-key", WEATHERSTACK_TRUST_PROXY_HEADERS=False)
    @patch("apps.weather.services.urlopen")
    def test_private_request_ip_uses_default_lagos_and_persists_success(self, mocked_urlopen):
        mocked_urlopen.return_value = self.mock_response()
        request = self.factory.get("/dashboard/super-admin/", REMOTE_ADDR="127.0.0.1")

        result = self.service.get_current_weather(request) or {}

        self.assertEqual(self.service.get_location(request), "Lagos, Nigeria")
        self.assertEqual(result["current"]["temperature"], 30)
        self.assertFalse(result["is_stale"])
        self.assertEqual(WeatherSnapshot.objects.count(), 1)
        self.assertEqual(WeatherApiUsage.objects.get().request_count, 1)

    @override_settings(WEATHERSTACK_API_KEY="test-key")
    @patch("apps.weather.services.urlopen")
    def test_successful_response_is_reused_for_24_hours(self, mocked_urlopen):
        mocked_urlopen.return_value = self.mock_response()
        request = self.factory.get("/dashboard/super-admin/", REMOTE_ADDR="8.8.8.8")

        first = self.service.get_current_weather(request) or {}
        second = self.service.get_current_weather(request) or {}

        self.assertEqual(first["location"]["name"], second["location"]["name"])
        self.assertEqual(mocked_urlopen.call_count, 1)
        self.assertEqual(WeatherApiUsage.objects.get().request_count, 1)
        self.assertNotIn("8.8.8.8", str(WeatherSnapshot.objects.values("cache_key", "payload").get()))

    @override_settings(WEATHERSTACK_API_KEY="test-key", WEATHERSTACK_MONTHLY_REQUEST_LIMIT=1)
    @patch("apps.weather.services.urlopen")
    def test_monthly_budget_prevents_requests_after_limit(self, mocked_urlopen):
        WeatherApiUsage.objects.create(month=timezone.localdate().replace(day=1), request_count=1)
        request = self.factory.get("/dashboard/super-admin/", REMOTE_ADDR="127.0.0.1")

        result = self.service.get_current_weather(request)

        self.assertIsNone(result)
        mocked_urlopen.assert_not_called()

    @override_settings(WEATHERSTACK_API_KEY="test-key")
    @patch("apps.weather.services.urlopen", side_effect=TimeoutError("provider timeout"))
    def test_provider_failure_does_not_save_unvalidated_weather(self, _mocked_urlopen):
        request = self.factory.get("/dashboard/super-admin/", REMOTE_ADDR="127.0.0.1")

        self.assertIsNone(self.service.get_current_weather(request))
        self.assertFalse(WeatherSnapshot.objects.get().payload)
        self.assertEqual(WeatherApiUsage.objects.get().request_count, 1)