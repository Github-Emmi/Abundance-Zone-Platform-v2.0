from datetime import datetime, timezone as datetime_timezone
from unittest.mock import patch

from django.test import TestCase, override_settings

from apps.ai.bible import DailyBibleVerseService
from apps.ai.models import DailyBibleVerse


class DailyBibleVerseServiceTests(TestCase):
    @override_settings(TIME_ZONE="Africa/Lagos")
    @patch("apps.ai.bible.DailyBibleVerseService._generate_openrouter", return_value=None)
    @patch("apps.ai.bible.timezone.now")
    def test_verse_rolls_over_at_midnight_west_africa_time(self, mocked_now, _mocked_generate):
        mocked_now.return_value = datetime(2026, 12, 29, 23, 30, tzinfo=datetime_timezone.utc)

        verse = DailyBibleVerseService.get_today()

        self.assertEqual(verse.day.isoformat(), "2026-12-30")
        self.assertTrue(DailyBibleVerse.objects.filter(day="2026-12-30").exists())
