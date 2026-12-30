import hashlib
import hmac
import json
from datetime import datetime, timezone as datetime_timezone
from unittest.mock import Mock, patch

from django.template.loader import render_to_string
from django.conf import settings
from django.test import RequestFactory, TestCase, override_settings
from django.utils import timezone

from .models import WeatherApiUsage, WeatherSnapshot
from .services import WeatherstackWeatherService


class WeatherstackWeatherServiceTests(TestCase):
    def setUp(self):
        self.summarizer = Mock()
        self.summarizer.summarize.return_value = "Cloudy, warm, and humid."
        self.service = WeatherstackWeatherService(summarizer=self.summarizer)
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
                "weather_code": 119,
                "astro": {"sunrise": "06:56 AM", "sunset": "06:41 PM"},
                "air_quality": {"pm2_5": "21.3"},
            },
        }

    def test_widget_renders_a_fallback_when_weather_is_unavailable(self):
        html = render_to_string("dashboards/partials/weather_widget.html", {"weather": None})

        self.assertIn("Oshodi/Isolo", html)
        self.assertIn("Live conditions unavailable", html)

    def test_widget_places_personalized_greeting_before_ai_summary(self):
        html = render_to_string("dashboards/partials/weather_widget.html", {
            "weather": {
                "location": {"name": "Lagos", "country": "Nigeria"},
                "current": {"temperature": 27, "weather_descriptions": ["Partly cloudy"]},
                "visual_condition": "cloudy",
                "greeting": "Good morning, Aghason Emmanuel!",
                "ai_summary": "27°C with partly cloudy skies.",
            },
        })

        self.assertLess(html.index("Good morning, Aghason Emmanuel!"), html.index("27°C with partly cloudy skies."))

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

    def test_visual_condition_matches_rain_sun_and_strong_wind(self):
        classify = self.service._visual_condition

        self.assertEqual(classify({"weather_descriptions": ["Light rain"]}), "rainy")
        self.assertEqual(classify({"weather_descriptions": ["Sunny"]}), "sunny")
        self.assertEqual(classify({"weather_descriptions": ["Cloudy"], "wind_speed": 28}), "windy")
        self.assertEqual(classify({"weather_descriptions": ["Clear"], "wind_speed": 28}), "windy")

    @patch("apps.weather.services.timezone.now")
    def test_greeting_uses_full_name_and_lagos_local_time(self, mocked_now):
        mocked_now.return_value = datetime(2026, 12, 29, 8, tzinfo=datetime_timezone.utc)
        request = self.factory.get("/dashboard/super-admin/")
        request.user = Mock(is_authenticated=True, get_full_name=Mock(return_value="Aghason Emmanuel"))

        greeting = self.service._user_greeting(request, {"timezone_id": "Africa/Lagos"})

        self.assertEqual(greeting, "Good morning, Aghason Emmanuel!")

    @override_settings(WEATHERSTACK_API_KEY="test-key")
    @patch("apps.weather.services.urlopen")
    def test_existing_fresh_snapshot_is_enriched_without_weather_request(self, mocked_urlopen):
        request = self.factory.get("/dashboard/super-admin/", REMOTE_ADDR="8.8.8.8")
        cache_key = hmac.new(settings.SECRET_KEY.encode(), b"8.8.8.8", hashlib.sha256).hexdigest()
        WeatherSnapshot.objects.create(
            cache_key=cache_key,
            fetched_at=timezone.now(),
            payload={
                "location": {"name": "Lagos", "country": "Nigeria"},
                "current": {"temperature": 27, "weather_descriptions": ["Partly cloudy"]},
            },
        )

        result = self.service.get_current_weather(request)

        mocked_urlopen.assert_not_called()
        self.assertEqual(result["visual_condition"], "cloudy")
        self.assertEqual(result["ai_summary"], "Cloudy, warm, and humid.")
        self.summarizer.summarize.assert_called_once_with(
            {"location": result["location"], "current": result["current"]}
        )

    @override_settings(WEATHERSTACK_API_KEY="test-key", WEATHERSTACK_TRUST_PROXY_HEADERS=False)
    @patch("apps.weather.services.urlopen")
    def test_private_request_ip_uses_default_oshodi_isolo_and_persists_success(self, mocked_urlopen):
        mocked_urlopen.return_value = self.mock_response()
        request = self.factory.get("/dashboard/super-admin/", REMOTE_ADDR="127.0.0.1")

        result = self.service.get_current_weather(request) or {}

        self.assertEqual(self.service.get_location(request), "Oshodi/Isolo")
        self.assertEqual(result["current"]["temperature"], 30)
        self.assertEqual(result["current"]["astro"]["sunrise"], "06:56 AM")
        self.assertEqual(result["current"]["air_quality"]["pm2_5"], "21.3")
        self.assertEqual(result["ai_summary"], "Cloudy, warm, and humid.")
        self.summarizer.summarize.assert_called_once_with(
            {"location": result["location"], "current": result["current"]}
        )
        self.assertFalse(result["is_stale"])
        self.assertEqual(WeatherSnapshot.objects.count(), 1)
        self.assertEqual(WeatherApiUsage.objects.get().request_count, 1)

    @override_settings(WEATHERSTACK_API_KEY="test-key")
    @patch("apps.weather.services.urlopen")
    def test_successful_response_is_reused_until_scheduled_refresh(self, mocked_urlopen):
        mocked_urlopen.return_value = self.mock_response()
        request = self.factory.get("/dashboard/super-admin/", REMOTE_ADDR="8.8.8.8")

        first = self.service.get_current_weather(request) or {}
        second = self.service.get_current_weather(request) or {}

        self.assertEqual(first["location"]["name"], second["location"]["name"])
        self.assertEqual(mocked_urlopen.call_count, 1)
        self.assertEqual(WeatherApiUsage.objects.get().request_count, 1)
        self.summarizer.summarize.assert_called_once()
        self.assertNotIn("8.8.8.8", str(WeatherSnapshot.objects.values("cache_key", "payload").get()))

    def test_weather_refreshes_at_830_am_wat_next_day(self):
        snapshot = WeatherSnapshot(
            fetched_at=datetime(2026, 12, 29, 19, 30, tzinfo=datetime_timezone.utc)
        )
        before_refresh = datetime(2026, 12, 30, 7, 29, tzinfo=datetime_timezone.utc)
        at_refresh = datetime(2026, 12, 30, 7, 30, tzinfo=datetime_timezone.utc)

        self.assertFalse(self.service._scheduled_refresh_due(snapshot, before_refresh))
        self.assertTrue(self.service._scheduled_refresh_due(snapshot, at_refresh))

        next_refresh = self.service._next_scheduled_refresh(before_refresh)
        self.assertEqual(next_refresh.isoformat(), "2026-12-30T08:30:00+01:00")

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