from dataclasses import dataclass

from django.urls import reverse


@dataclass(frozen=True)
class NavigationItem:
    label: str
    url: str
    icon: str
    active_prefix: str
    badge: str = ""

    def as_context(self, current_path: str) -> dict:
        return {
            "label": self.label,
            "url": self.url,
            "icon": self.icon,
            "badge": self.badge,
            "active": current_path == self.url or current_path.startswith(self.active_prefix),
        }


class SuperAdminNavigation:
    """Role-specific navigation registry; permissions stay enforced by views."""

    primary_items = (
        ("Dashboard", "accounts:dashboard_super_admin", "▦", "/accounts/dashboard/super-admin/"),
        ("Youth Management", "youths:list", "♙", "/youths/"),
        ("Events", "events:list", "▣", "/events/"),
        ("Attendance", "accounts:admin_attendance", "✓", "/accounts/attendance/"),
        ("Finance", "accounts:admin_finance", "$", "/accounts/finance/"),
        ("AI & Insights", "ai:dashboard", "✦", "/ai/"),
        ("Analytics", "analytics:dashboard", "⌁", "/analytics/"),
        ("Branches", "branches:dashboard", "⌂", "/branches/"),
        ("Departments", "departments:dashboard", "▤", "/departments/"),
    )
    admin_items = (
        ("Users & roles", "admin:accounts_user_changelist", "♙", "/admin/accounts/user/"),
    )

    @classmethod
    def build(cls, request) -> dict:
        primary = [
            NavigationItem(label, reverse(route), icon, prefix).as_context(request.path)
            for label, route, icon, prefix in cls.primary_items
        ]
        administration = [
            NavigationItem(label, reverse(route), icon, prefix).as_context(request.path)
            for label, route, icon, prefix in cls.admin_items
        ]
        administration.append(
            NavigationItem(
                "Settings",
                reverse("admin:accounts_user_change", args=[request.user.pk]),
                "⚙",
                "/admin/accounts/user/",
            ).as_context(request.path)
        )
        return {"primary": primary, "admin": administration}


def admin_navigation(request):
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return {"admin_navigation": {"primary": [], "admin": []}}
    role = "SUPER_ADMIN" if user.is_superuser or getattr(user, "role", "") == "SUPER_ADMIN" else getattr(user, "role", "")
    if role != "SUPER_ADMIN":
        return {"admin_navigation": {"primary": [], "admin": []}}
    return {"admin_navigation": SuperAdminNavigation.build(request)}
