from django.db import models


class MetricSnapshot(models.Model):
    name = models.CharField(max_length=100)
    value = models.DecimalField(max_digits=16, decimal_places=4)
    dimensions = models.JSONField(default=dict, blank=True)
    captured_at = models.DateField(auto_now_add=True)

    class Meta:
        ordering = ["-captured_at", "name"]
        unique_together = [("name", "captured_at")]
        verbose_name = "Analytics"
        verbose_name_plural = "Analytics"

    def __str__(self):
        return f"Analytics — {self.name} — {self.value}"
