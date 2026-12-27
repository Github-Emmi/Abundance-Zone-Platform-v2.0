from django.conf import settings
from django.contrib.auth.models import AbstractUser, Group, Permission
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        SUPER_ADMIN = "SUPER_ADMIN", "Super Admin"
        BRANCH_COORDINATOR = "BRANCH_COORDINATOR", "Branch Coordinator"
        DEPARTMENT_LEADER = "DEPARTMENT_LEADER", "Department Leader"
        YOUTH_MEMBER = "YOUTH_MEMBER", "Youth Member"

    role = models.CharField(max_length=32, choices=Role.choices, default=Role.YOUTH_MEMBER)
    phone = models.CharField(max_length=32, blank=True)
    is_verified = models.BooleanField(default=False)
    branch = models.ForeignKey("branches.Branch", null=True, blank=True, on_delete=models.SET_NULL, related_name="members")
    department = models.ForeignKey("departments.Department", null=True, blank=True, on_delete=models.SET_NULL, related_name="members")
    groups = models.ManyToManyField(Group, blank=True, related_name="abundance_zone_users")
    user_permissions = models.ManyToManyField(Permission, blank=True, related_name="abundance_zone_user_permissions")

    @property
    def is_super_administrator(self):
        return self.role == self.Role.SUPER_ADMIN or self.is_superuser

    def save(self, *args, **kwargs):
        if self.role == self.Role.SUPER_ADMIN:
            self.is_staff = True
        super().save(*args, **kwargs)


class RefreshToken(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="refresh_tokens")
    token_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def revoke(self):
        from django.utils import timezone

        self.revoked_at = timezone.now()
        self.save(update_fields=["revoked_at"])
