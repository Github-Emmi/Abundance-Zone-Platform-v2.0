from django.db import models


class WeatherSnapshot(models.Model):
    cache_key = models.CharField(max_length=64, unique=True)
    payload = models.JSONField(default=dict, blank=True)
    fetched_at = models.DateTimeField(null=True, blank=True)
    last_attempt_at = models.DateTimeField(null=True, blank=True)
    retry_after = models.DateTimeField(null=True, blank=True)
    refresh_lock_until = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-fetched_at"]

    def __str__(self):
        return f"Weather snapshot {self.cache_key[:12]}"


class WeatherApiUsage(models.Model):
    month = models.DateField(unique=True)
    request_count = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["-month"]
        verbose_name = "Weather API usage"
        verbose_name_plural = "Weather API usage"

    def __str__(self):
        return f"Weatherstack requests for {self.month:%Y-%m}: {self.request_count}"