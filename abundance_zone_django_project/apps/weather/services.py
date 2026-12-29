import hashlib
import hmac
import ipaddress
import json
from abc import ABC, abstractmethod
from datetime import timedelta
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import WeatherApiUsage, WeatherSnapshot


class WeatherProvider(ABC):
    @abstractmethod
    def fetch_current(self, location):
        """Return validated provider location and current-condition data."""


class RequestLocationMixin:
    def get_user_ip(self, request):
        if request is None:
            return None

        candidate = request.META.get("REMOTE_ADDR", "")
        if settings.WEATHERSTACK_TRUST_PROXY_HEADERS:
            forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
            if forwarded:
                candidate = forwarded.split(",")[0].strip()

        try:
            address = ipaddress.ip_address(candidate)
        except ValueError:
            return None
        return str(address) if address.is_global else None

    def get_location(self, request):
        return self.get_user_ip(request) or settings.WEATHERSTACK_LOCATION


class WeatherstackWeatherService(RequestLocationMixin, WeatherProvider):
    endpoint = "https://api.weatherstack.com/current"
    snapshot_ttl = timedelta(hours=24)
    retry_delay = timedelta(hours=6)
    refresh_lease = timedelta(seconds=30)
    location_fields = ("name", "region", "country", "localtime", "timezone_id")
    current_fields = (
        "observation_time", "temperature", "feelslike", "weather_descriptions", "weather_icons",
        "humidity", "wind_speed", "wind_degree", "wind_dir", "pressure", "visibility",
        "cloudcover", "uv_index", "precip",
    )

    def get_current_weather(self, request=None):
        if not settings.WEATHERSTACK_API_KEY:
            return None

        location = self.get_location(request)
        cache_key = hmac.new(
            settings.SECRET_KEY.encode("utf-8"),
            location.casefold().encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        snapshot, _ = WeatherSnapshot.objects.get_or_create(cache_key=cache_key)
        now = timezone.now()

        if snapshot.fetched_at and now - snapshot.fetched_at < self.snapshot_ttl:
            return self._view_data(snapshot, stale=False)
        if snapshot.retry_after and now < snapshot.retry_after:
            return self._view_data(snapshot, stale=bool(snapshot.payload))
        if not self._claim_refresh(snapshot, now):
            snapshot.refresh_from_db()
            return self._view_data(snapshot, stale=bool(snapshot.payload))
        if not self._reserve_request(now):
            snapshot.refresh_lock_until = None
            snapshot.retry_after = self._next_month(now)
            snapshot.save(update_fields=["refresh_lock_until", "retry_after"])
            return self._view_data(snapshot, stale=bool(snapshot.payload))

        try:
            payload = self.fetch_current(location)
        except (HTTPError, URLError, TimeoutError, OSError, ValueError):
            snapshot.last_attempt_at = now
            snapshot.retry_after = now + self.retry_delay
            snapshot.refresh_lock_until = None
            snapshot.save(update_fields=["last_attempt_at", "retry_after", "refresh_lock_until"])
            return self._view_data(snapshot, stale=bool(snapshot.payload))

        snapshot.payload = payload
        snapshot.fetched_at = now
        snapshot.last_attempt_at = now
        snapshot.retry_after = None
        snapshot.refresh_lock_until = None
        snapshot.save(
            update_fields=["payload", "fetched_at", "last_attempt_at", "retry_after", "refresh_lock_until"]
        )
        return self._view_data(snapshot, stale=False)

    def fetch_current(self, location):
        query = urlencode({"access_key": settings.WEATHERSTACK_API_KEY, "query": location, "units": "m"})
        request = Request(f"{self.endpoint}?{query}", headers={"Accept": "application/json"})
        with urlopen(request, timeout=settings.WEATHERSTACK_TIMEOUT_SECONDS) as response:
            if response.status != 200:
                raise URLError(f"Weatherstack returned HTTP {response.status}")
            result = json.loads(response.read().decode("utf-8"))

        if not isinstance(result, dict) or result.get("error"):
            raise ValueError("Weatherstack returned an API error")
        location_data = result.get("location")
        current_data = result.get("current")
        if not isinstance(location_data, dict) or not isinstance(current_data, dict):
            raise ValueError("Weatherstack response did not contain current conditions")

        clean_location = {key: location_data[key] for key in self.location_fields if key in location_data}
        clean_current = {key: current_data[key] for key in self.current_fields if key in current_data}
        icons = clean_current.get("weather_icons") or []
        if icons and isinstance(icons[0], str) and icons[0].startswith("http://"):
            icons[0] = "https://" + icons[0][len("http://"):]
        return {"location": clean_location, "current": clean_current}

    @staticmethod
    def _claim_refresh(snapshot, now):
        return WeatherSnapshot.objects.filter(pk=snapshot.pk).filter(
            Q(refresh_lock_until__isnull=True) | Q(refresh_lock_until__lt=now)
        ).filter(Q(retry_after__isnull=True) | Q(retry_after__lte=now)).update(
            refresh_lock_until=now + WeatherstackWeatherService.refresh_lease,
            last_attempt_at=now,
        ) == 1

    @staticmethod
    def _reserve_request(now):
        month = now.date().replace(day=1)
        with transaction.atomic():
            usage, _ = WeatherApiUsage.objects.select_for_update().get_or_create(month=month)
            if usage.request_count >= settings.WEATHERSTACK_MONTHLY_REQUEST_LIMIT:
                return False
            usage.request_count += 1
            usage.save(update_fields=["request_count"])
            return True

    @staticmethod
    def _next_month(now):
        if now.month == 12:
            return now.replace(year=now.year + 1, month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
        return now.replace(month=now.month + 1, day=1, hour=0, minute=0, second=0, microsecond=0)

    @staticmethod
    def _view_data(snapshot, stale):
        if not snapshot.payload:
            return None
        return {**snapshot.payload, "fetched_at": snapshot.fetched_at, "is_stale": stale}