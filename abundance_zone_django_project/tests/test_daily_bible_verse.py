from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.test import Client, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.ai.bible import DailyBibleVerseService
from apps.ai.models import DailyBibleVerse


@pytest.mark.django_db
def test_daily_verse_is_generated_once_and_reused_for_local_day():
    generated = {
        "reference": "Psalm 23:1",
        "verse_text": "The LORD is my shepherd; I shall not want.",
        "reflection": "Find confidence in being guided.",
        "prayer": "Guide me today. Amen.",
        "provider": "OpenRouter",
    }
    with patch.object(DailyBibleVerseService, "_generate_openrouter", return_value=generated) as generate:
        first = DailyBibleVerseService.get_today()
        second = DailyBibleVerseService.get_today()

    assert first.pk == second.pk
    assert first.day == timezone.localdate()
    assert first.provider == "OpenRouter"
    generate.assert_called_once()
    assert DailyBibleVerse.objects.filter(day=timezone.localdate()).count() == 1


@pytest.mark.django_db
def test_daily_verse_falls_back_when_openrouter_is_not_configured():
    with override_settings(OPENROUTER_API_KEY=""):
        verse = DailyBibleVerseService.get_today()

    assert verse.day == timezone.localdate()
    assert verse.reference
    assert verse.verse_text
    assert verse.provider == "Public-domain fallback"


@pytest.mark.django_db
def test_super_admin_dashboard_shows_daily_verse_instead_of_revenue_chart():
    user = get_user_model().objects.create_user(username="verse-admin", role="SUPER_ADMIN")
    client = Client()
    client.force_login(user)

    response = client.get(reverse("accounts:dashboard_super_admin"))

    assert response.status_code == 200
    assert b"Verse of the day" in response.content
    assert b"Powered by" in response.content
    assert b"revenueChart" not in response.content
