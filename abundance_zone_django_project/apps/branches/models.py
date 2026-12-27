from django.conf import settings
from django.db import models


class Branch(models.Model):
    name = models.CharField(max_length=160, unique=True)
    code = models.CharField(max_length=32, unique=True)
    address = models.TextField(blank=True)
    coordinator = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="coordinated_branches")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name
