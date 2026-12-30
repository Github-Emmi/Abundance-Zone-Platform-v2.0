import hashlib
import hmac
import ipaddress
import json
from abc import ABC, abstractmethod
from datetime import datetime, time, timedelta
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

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


class WeatherInsightSummarizer:
    system_prompt = (
        "Write one concise factual sentence for a weather dashboard. Use only the supplied Weatherstack JSON. "
        "No greeting, advice, subjective judgments, time-of-day claims, or forecast. Include the available "
        "location, condition, temperature, feels-like, humidity, wind, and UV details; mention sunrise, sunset, "
        "or air-quality values only when present. Do not infer pollutant severity or invent missing values. "
        "Consider all supplied properties, but keep the sentence readable."
    )

    def summarize(self, payload):
        from apps.ai.services import GeminiProvider, OpenRouterProvider

        message = {"role": "user", "content": json.dumps(payload, ensure_ascii=True, sort_keys=True)}
        for provider in (OpenRouterProvider(), GeminiProvider()):
            try:
                result = provider.generate(self.system_prompt, [message])
            except Exception:
                continue
            if isinstance(result, str) and result.strip():
                return result.strip()
        return "AI weather summary is temporarily unavailable; current conditions are shown above."


class WeatherstackWeatherService(RequestLocationMixin, WeatherProvider):
    endpoint = "https://api.weatherstack.com/current"
    wat = ZoneInfo("Africa/Lagos")
    refresh_hour = 8
    refresh_minute = 30
    retry_delay = timedelta(hours=6)
    refresh_lease = timedelta(seconds=30)
    summary_version = 3

    def __init__(self, summarizer=None):
        self.summarizer = summarizer or WeatherInsightSummarizer()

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

        if not self._scheduled_refresh_due(snapshot, now):
            return self._present_snapshot(snapshot, stale=False, request=request)
        if snapshot.retry_after and now < snapshot.retry_after:
            return self._present_snapshot(snapshot, stale=bool(snapshot.payload), request=request)
        if not self._claim_refresh(snapshot, now):
            snapshot.refresh_from_db()
            return self._present_snapshot(snapshot, stale=bool(snapshot.payload), request=request)
        if not self._reserve_request(now):
            snapshot.refresh_lock_until = None
            snapshot.retry_after = self._next_month(now)
            snapshot.save(update_fields=["refresh_lock_until", "retry_after"])
            return self._present_snapshot(snapshot, stale=bool(snapshot.payload), request=request)

        try:
            payload = self.fetch_current(location)
        except (HTTPError, URLError, TimeoutError, OSError, ValueError):
            snapshot.last_attempt_at = now
            snapshot.retry_after = now + self.retry_delay
            snapshot.refresh_lock_until = None
            snapshot.save(update_fields=["last_attempt_at", "retry_after", "refresh_lock_until"])
            return self._present_snapshot(snapshot, stale=bool(snapshot.payload), request=request)

        payload["visual_condition"] = self._visual_condition(payload["current"])
        try:
            payload["ai_summary"] = self.summarizer.summarize(
                {"location": payload["location"], "current": payload["current"]}
            )
        except Exception:
            payload["ai_summary"] = "AI weather summary is temporarily unavailable; current conditions are shown above."
        payload["summary_version"] = self.summary_version
        snapshot.payload = payload
        snapshot.fetched_at = now
        snapshot.last_attempt_at = now
        snapshot.retry_after = None
        snapshot.refresh_lock_until = None
        snapshot.save(
            update_fields=["payload", "fetched_at", "last_attempt_at", "retry_after", "refresh_lock_until"]
        )
        return self._present_snapshot(snapshot, stale=False, request=request)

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

        clean_location = dict(location_data)
        clean_current = dict(current_data)
        icons = clean_current.get("weather_icons") or []
        if isinstance(icons, list) and icons and isinstance(icons[0], str) and icons[0].startswith("http://"):
            icons[0] = "https://" + icons[0][len("http://"):]
        return {"location": clean_location, "current": clean_current}

    @staticmethod
    def _visual_condition(current):
        descriptions = current.get("weather_descriptions") or []
        if isinstance(descriptions, str):
            descriptions = [descriptions]
        description = " ".join(descriptions).casefold()
        if any(term in description for term in ("rain", "drizzle", "shower", "thunder", "storm", "sleet")):
            return "rainy"
        try:
            if float(current.get("wind_speed", 0)) >= 25:
                return "windy"
        except (TypeError, ValueError):
            pass
        if any(term in description for term in ("sunny", "clear", "fair")):
            return "sunny"
        return "cloudy"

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

    def _scheduled_refresh_cutoff(self, now):
        wat_now = now.astimezone(self.wat)
        return datetime.combine(
            wat_now.date(),
            time(hour=self.refresh_hour, minute=self.refresh_minute),
            tzinfo=self.wat,
        )

    def _next_scheduled_refresh(self, now):
        cutoff = self._scheduled_refresh_cutoff(now)
        wat_now = now.astimezone(self.wat)
        if wat_now >= cutoff:
            cutoff = cutoff + timedelta(days=1)
        return cutoff

    def _scheduled_refresh_due(self, snapshot, now):
        if not snapshot.fetched_at:
            return True
        cutoff = self._scheduled_refresh_cutoff(now)
        wat_now = now.astimezone(self.wat)
        if wat_now < cutoff:
            previous_cutoff = cutoff - timedelta(days=1)
            fetched_wat = snapshot.fetched_at.astimezone(self.wat)
            return fetched_wat < previous_cutoff
        fetched_wat = snapshot.fetched_at.astimezone(self.wat)
        return fetched_wat < cutoff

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

    def _enrich_snapshot(self, snapshot, stale):
        if not snapshot.payload:
            return None

        payload = dict(snapshot.payload)
        current = payload.get("current") or {}
        changed = False
        if "visual_condition" not in payload:
            payload["visual_condition"] = self._visual_condition(current)
            changed = True
        if not payload.get("ai_summary") or payload.get("summary_version") != self.summary_version:
            try:
                payload["ai_summary"] = self.summarizer.summarize(
                    {"location": payload.get("location", {}), "current": current}
                )
            except Exception:
                payload["ai_summary"] = "AI weather summary is temporarily unavailable; current conditions are shown above."
            changed = True
        payload["summary_version"] = self.summary_version
        if changed:
            snapshot.payload = payload
            snapshot.save(update_fields=["payload"])
        return {**payload, "fetched_at": snapshot.fetched_at, "is_stale": stale}

    def _present_snapshot(self, snapshot, stale, request):
        result = self._enrich_snapshot(snapshot, stale)
        if result:
            result["greeting"] = self._user_greeting(request, result.get("location", {}))
            result["next_refresh_at"] = self._next_scheduled_refresh(timezone.now())
        return result

    @staticmethod
    def _user_greeting(request, location):
        user = getattr(request, "user", None)
        name = ""
        if user and getattr(user, "is_authenticated", False):
            name = user.get_full_name().strip() or user.get_username()
        name = name or "there"

        try:
            local_time = timezone.now().astimezone(ZoneInfo(location.get("timezone_id", "Africa/Lagos")))
        except (KeyError, TypeError, ValueError):
            local_time = timezone.localtime()
        hour = local_time.hour
        if 5 <= hour < 12:
            greeting = "Good morning"
        elif 12 <= hour < 17:
            greeting = "Good afternoon"
        else:
            greeting = "Good evening"
        return f"{greeting}, {name}!"