import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse


@pytest.mark.django_db
def test_super_admin_dashboard_requires_login(client):
    response = client.get(reverse("accounts:dashboard"))
    assert response.status_code == 302


@pytest.mark.django_db
def test_super_admin_dashboard(client):
    user = get_user_model().objects.create_user(username="admin", password="test-password", role="SUPER_ADMIN")
    client.force_login(user)
    response = client.get(reverse("accounts:dashboard"))
    assert response.status_code == 302
    assert response.url == reverse("accounts:dashboard_super_admin")


@pytest.mark.django_db
def test_role_model(client):
    user = get_user_model().objects.create_user(username="member", role="YOUTH_MEMBER")
    assert user.role == "YOUTH_MEMBER"


@pytest.mark.django_db
def test_analytics_csv_export(client):
    user = get_user_model().objects.create_user(username="csvadmin", role="SUPER_ADMIN")
    client.force_login(user)
    response = client.get(reverse("analytics:export_csv"))
    assert response.status_code == 200
    assert response["Content-Type"] == "text/csv"


@pytest.mark.django_db
def test_role_login_redirect(client):
    user = get_user_model().objects.create_user(username="leader", password="test-password", role="DEPARTMENT_LEADER")
    response = client.post(reverse("accounts:login"), {"username": "leader", "password": "test-password"})
    assert response.status_code == 302
    assert response.url == reverse("accounts:dashboard_department_leader")


@pytest.mark.django_db
def test_wrong_role_dashboard_redirects_to_owned_dashboard(client):
    user = get_user_model().objects.create_user(username="coordinator", password="test-password", role="BRANCH_COORDINATOR")
    client.force_login(user)
    response = client.get(reverse("accounts:dashboard_super_admin"))
    assert response.status_code == 302
    assert response.url == reverse("accounts:dashboard_coordinator")


@pytest.mark.django_db
def test_health_endpoint_is_public_and_lightweight(client):
    response = client.get(reverse("healthz"))

    assert response.status_code == 200
    assert response.content == b"ok"
    assert response["Content-Type"].startswith("text/plain")
