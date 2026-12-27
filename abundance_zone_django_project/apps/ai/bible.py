import json
from urllib.error import URLError
from urllib.request import Request, urlopen

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import DailyBibleVerse


class DailyBibleVerseService:
    """Returns one shared, locally dated verse; OpenRouter is the only AI provider."""

    FALLBACK_VERSES = (
        ("Psalm 119:105", "Thy word is a lamp unto my feet, and a light unto my path."),
        ("Joshua 1:9", "Be strong and of a good courage; be not afraid, neither be thou dismayed."),
        ("Proverbs 3:5", "Trust in the LORD with all thine heart; and lean not unto thine own understanding."),
        ("Matthew 5:16", "Let your light so shine before men, that they may see your good works."),
        ("Philippians 4:6", "Be careful for nothing; but in every thing by prayer and supplication let your requests be made known unto God."),
        ("Psalm 23:1", "The LORD is my shepherd; I shall not want."),
        ("Isaiah 40:31", "They that wait upon the LORD shall renew their strength; they shall mount up with wings as eagles."),
    )

    @classmethod
    def get_today(cls):
        day = timezone.localdate()
        verse = DailyBibleVerse.objects.filter(day=day).first()
        if verse:
            return verse

        generated = cls._generate_openrouter(day)
        if generated is None:
            reference, verse_text = cls.FALLBACK_VERSES[day.toordinal() % len(cls.FALLBACK_VERSES)]
            generated = {
                "reference": reference,
                "verse_text": verse_text,
                "reflection": "Take a quiet moment to consider how this promise can guide your choices and encourage someone today.",
                "prayer": "God, give me wisdom to live this truth with kindness and courage today. Amen.",
                "provider": "Public-domain fallback",
            }

        try:
            with transaction.atomic():
                verse, _ = DailyBibleVerse.objects.get_or_create(day=day, defaults=generated)
                return verse
        except IntegrityError:
            return DailyBibleVerse.objects.get(day=day)

    @staticmethod
    def _generate_openrouter(day):
        api_key = settings.OPENROUTER_API_KEY
        if not api_key:
            return None

        payload = {
            "model": settings.OPENROUTER_MODEL,
            "temperature": 0.8,
            "max_tokens": 350,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Create a concise daily Christian encouragement using a public-domain KJV Bible verse. "
                        "Return only valid JSON with keys reference, verse_text, reflection, prayer. "
                        "Do not quote copyrighted translations. Keep the reflection warm, respectful, and under 60 words."
                    ),
                },
                {"role": "user", "content": f"Create today's verse for {day.isoformat()}."},
            ],
        }
        request = Request(
            "https://openrouter.ai/api/v1/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://abundance-zone.local",
                "X-Title": "Abundance Zone Daily Verse",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=12) as response:
                result = json.loads(response.read().decode("utf-8"))
            content = result["choices"][0]["message"]["content"]
            verse = json.loads(content)
            if not all(verse.get(key) for key in ("reference", "verse_text", "reflection")):
                return None
            verse["prayer"] = verse.get("prayer", "")
            verse["provider"] = "OpenRouter"
            return verse
        except (URLError, TimeoutError, ValueError, KeyError, TypeError, json.JSONDecodeError):
            return None
