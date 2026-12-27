import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.branches.models import Branch
from apps.departments.models import Department
from apps.youths.models import Youth


MODULE_ROUTES = (
    ("admin_youths", "Youth Management"),
    ("admin_events", "Events"),
    ("admin_attendance", "Attendance"),
    ("admin_finance", "Finance"),
    ("admin_analytics", "Analytics"),
    ("admin_branches", "Branches"),
    ("admin_departments", "Departments"),
    ("admin_notifications", "Notifications"),
)


@pytest.mark.django_db
def test_super_admin_dashboard_uses_reusable_shell(client):
    user = get_user_model().objects.create_user(
        username="shell-admin", password="safe-test-pass", role="SUPER_ADMIN"
    )
    client.force_login(user)
    response = client.get(reverse("accounts:dashboard_super_admin"))

    assert response.status_code == 200
    assert b"Youth Management" in response.content
    assert b"Events" in response.content
    assert b"Users &amp; roles" in response.content or b"Users & roles" in response.content
    assert b"aria-controls=\"administration-nav\"" in response.content
    assert b"System configuration" not in response.content
    assert b"Audit logs" not in response.content
    assert b"contentinfo" in response.content
    assert b"Youth growth" in response.content


@pytest.mark.django_db
def test_super_admin_module_routes_render_and_are_role_protected(client):
    user = get_user_model().objects.create_user(
        username="module-admin", password="safe-test-pass", role="SUPER_ADMIN"
    )
    client.force_login(user)

    for route_name, heading in MODULE_ROUTES:
        response = client.get(reverse(f"accounts:{route_name}"))
        assert response.status_code == 200
        assert heading.encode() in response.content
        assert b"admin-sidebar" in response.content


@pytest.mark.django_db
def test_non_admin_cannot_open_super_admin_modules(client):
    user = get_user_model().objects.create_user(
        username="module-member", password="safe-test-pass", role="YOUTH_MEMBER"
    )
    client.force_login(user)
    client.raise_request_exception = False

    response = client.get(reverse("accounts:admin_youths"))

    assert response.status_code == 403


@pytest.mark.django_db
def test_super_admin_dashboard_recent_activity_and_exact_attendance_rate(client):
    user = get_user_model().objects.create_user(username="metric-admin", password="safe-test-pass", role="SUPER_ADMIN")
    branch = Branch.objects.create(name="Metric Branch", code="MT-01")
    department = Department.objects.create(branch=branch, name="Metric Dept")
    for index in range(6):
        youth_user = get_user_model().objects.create_user(username=f"metric-youth-{index}", role="YOUTH_MEMBER", branch=branch, department=department)
        Youth.objects.create(user=youth_user, branch=branch, department=department, status=Youth.Status.ACTIVE)
    client.force_login(user)

    response = client.get(reverse("accounts:dashboard_super_admin"))

    assert response.status_code == 200
    assert b"Attendance rate" in response.content
    assert b"Exact recorded-period attendance rate" in response.content
    assert b"Recent activity" in response.content
    assert b"Show 5 more" in response.content


@pytest.mark.django_db
def test_admin_shell_messages_render_glass_dismiss_control(client):
    from django.contrib.messages.storage.base import Message
    from django.template.loader import render_to_string

    rendered = render_to_string("components/messages.html", {"messages": [Message(25, "Youth profile saved")]})
    assert "Dismiss notification" in rendered
    assert "az-glass-toast" in rendered


def test_floating_ai_panel_is_inset_from_browser_edges():
    from pathlib import Path

    project_root = Path(__file__).resolve().parents[1]
    template = (project_root / "templates/components/ai_floating_chat.html").read_text()
    assert "top-[max(env(safe-area-inset-top),1rem)]" in template
    assert "sm:bottom-24" in template
