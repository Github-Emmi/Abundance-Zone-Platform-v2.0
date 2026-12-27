import json

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.branches.models import Branch
from apps.departments.models import Department
from apps.events.models import Event
from apps.finance.models import Payment, Pledge
from apps.youths.models import Youth


@pytest.fixture
def api_setup(db):
    user_model = get_user_model()
    super_admin = user_model.objects.create_user(username="api-admin", role="SUPER_ADMIN", password="safe-pass")
    coordinator = user_model.objects.create_user(username="api-coordinator", role="BRANCH_COORDINATOR", password="safe-pass")
    other_coordinator = user_model.objects.create_user(username="api-other-coordinator", role="BRANCH_COORDINATOR", password="safe-pass")
    branch = Branch.objects.create(name="API Central", code="API-C", coordinator=coordinator)
    other_branch = Branch.objects.create(name="API North", code="API-N", coordinator=other_coordinator)
    department = Department.objects.create(branch=branch, name="API Music")
    youth_user = user_model.objects.create_user(username="api-youth", role="YOUTH_MEMBER", branch=branch, department=department)
    youth = Youth.objects.create(user=youth_user, branch=branch, department=department, status=Youth.Status.ACTIVE)
    event = Event.objects.create(
        title="API Event",
        event_type=Event.EventType.SPECIAL_EVENT,
        branch=branch,
        starts_at="2027-01-01T10:00:00Z",
        status=Event.Status.SCHEDULED,
        created_by=super_admin,
    )
    return {
        "admin": super_admin,
        "coordinator": coordinator,
        "branch": branch,
        "other_branch": other_branch,
        "department": department,
        "youth": youth,
        "youth_user": youth_user,
        "event": event,
    }


@pytest.mark.django_db
def test_rest_api_requires_authentication(client):
    response = client.get(reverse("api:branch-list"))
    assert response.status_code in (401, 403)


@pytest.mark.django_db
def test_coordinator_rest_lists_are_branch_scoped(client, api_setup):
    client.force_login(api_setup["coordinator"])

    branches = client.get(reverse("api:branch-list"))
    departments = client.get(reverse("api:department-list"))
    youths = client.get(reverse("api:youth-list"))

    assert branches.status_code == departments.status_code == youths.status_code == 200
    assert [row["id"] for row in branches.data["results"]] == [api_setup["branch"].pk]
    assert [row["id"] for row in departments.data["results"]] == [api_setup["department"].pk]
    assert [row["id"] for row in youths.data["results"]] == [api_setup["youth"].pk]


@pytest.mark.django_db
def test_branch_api_exposes_scoped_departments_youths_and_stats(client, api_setup):
    client.force_login(api_setup["coordinator"])
    branch_id = api_setup["branch"].pk

    departments = client.get(reverse("api:branch-departments", args=[branch_id]))
    youths = client.get(reverse("api:branch-youths", args=[branch_id]))
    stats = client.get(reverse("api:branch-stats", args=[branch_id]))

    assert departments.status_code == youths.status_code == stats.status_code == 200
    assert departments.data["results"][0]["name"] == "API Music"
    assert youths.data["results"][0]["id"] == api_setup["youth"].pk
    assert stats.data["youth_count"] == 1


@pytest.mark.django_db
def test_api_delete_actions_preserve_branch_and_department_history(client, api_setup):
    client.force_login(api_setup["admin"])

    branch_result = client.delete(reverse("api:branch-detail", args=[api_setup["other_branch"].pk]))
    department_result = client.delete(reverse("api:department-detail", args=[api_setup["department"].pk]))

    api_setup["other_branch"].refresh_from_db()
    api_setup["department"].refresh_from_db()
    assert branch_result.status_code == department_result.status_code == 204
    assert not api_setup["other_branch"].is_active
    assert not api_setup["department"].is_active
    assert Branch.objects.filter(pk=api_setup["other_branch"].pk).exists()
    assert Department.objects.filter(pk=api_setup["department"].pk).exists()


@pytest.mark.django_db
def test_event_api_delete_cancels_instead_of_removing_history(client, api_setup):
    client.force_login(api_setup["admin"])

    response = client.delete(reverse("api:event-detail", args=[api_setup["event"].pk]))

    api_setup["event"].refresh_from_db()
    assert response.status_code == 204
    assert api_setup["event"].status == Event.Status.CANCELLED
    assert Event.objects.filter(pk=api_setup["event"].pk).exists()


@pytest.mark.django_db
def test_coordinator_can_read_but_cannot_mutate_regional_event(client, api_setup):
    regional_event = Event.objects.create(
        title="Regional API Event",
        event_type=Event.EventType.REGIONAL_MEETING,
        is_regional=True,
        starts_at="2027-01-02T10:00:00Z",
        status=Event.Status.SCHEDULED,
        created_by=api_setup["admin"],
    )
    client.force_login(api_setup["coordinator"])

    read = client.get(reverse("api:event-detail", args=[regional_event.pk]))
    write = client.patch(
        reverse("api:event-detail", args=[regional_event.pk]),
        {"title": "Changed by coordinator"},
        content_type="application/json",
    )

    assert read.status_code == 200
    assert write.status_code == 404
    regional_event.refresh_from_db()
    assert regional_event.title == "Regional API Event"


@pytest.mark.django_db
def test_attendance_bulk_rejects_non_object_rows(client, api_setup):
    client.force_login(api_setup["coordinator"])

    response = client.post(reverse("api:attendance-bulk"), {
        "event_id": api_setup["event"].pk,
        "records": ["not-an-object"],
    }, content_type="application/json")

    assert response.status_code == 400
    assert "Each attendance record must be an object." in str(response.data)


@pytest.mark.django_db
def test_department_api_creates_and_assigns_same_branch_youth(client, api_setup):
    client.force_login(api_setup["coordinator"])

    response = client.post(reverse("api:department-list"), {
        "branch": api_setup["branch"].pk,
        "name": "API Outreach",
        "description": "Regional outreach team",
        "leader_youth_id": api_setup["youth"].pk,
    }, content_type="application/json")

    assert response.status_code == 201, response.content
    department = Department.objects.get(pk=response.data["id"])
    api_setup["youth"].refresh_from_db()
    api_setup["youth_user"].refresh_from_db()
    assert department.leader == api_setup["youth_user"]
    assert api_setup["youth"].department == department
    assert api_setup["youth_user"].role == "DEPARTMENT_LEADER"


@pytest.mark.django_db
def test_coordinator_cannot_create_department_for_another_branch(client, api_setup):
    client.force_login(api_setup["coordinator"])

    response = client.post(reverse("api:department-list"), {
        "branch": api_setup["other_branch"].pk,
        "name": "Out of scope",
    }, content_type="application/json")

    assert response.status_code == 400
    assert not Department.objects.filter(name="Out of scope").exists()


@pytest.mark.django_db
def test_graphql_exposes_scoped_domain_data(client, api_setup):
    client.force_login(api_setup["coordinator"])
    response = client.post("/graphql/", data=json.dumps({
        "query": "{ health branches { name youthCount } departments { name memberCount } youths { fullName } events { title } }",
    }), content_type="application/json")

    assert response.status_code == 200
    payload = response.json()
    assert "errors" not in payload
    assert payload["data"]["health"] == "ok"
    assert payload["data"]["branches"][0]["name"] == "API Central"
    assert payload["data"]["branches"][0]["youthCount"] == 1
    assert payload["data"]["departments"][0]["name"] == "API Music"
    assert payload["data"]["youths"][0]["fullName"] == "api-youth"
    assert payload["data"]["events"][0]["title"] == "API Event"


@pytest.mark.django_db
def test_graphql_requires_authentication_for_domain_queries(client):
    response = client.post("/graphql/", data=json.dumps({"query": "{ branches { name } }"}), content_type="application/json")

    assert response.status_code == 200
    assert response.json()["errors"][0]["message"] == "Authentication is required for this query."


@pytest.mark.django_db
def test_api_current_user_returns_role_and_branch(client, api_setup):
    client.force_login(api_setup["coordinator"])
    response = client.get(reverse("api:current-user"))

    assert response.status_code == 200
    assert response.data["role"] == "BRANCH_COORDINATOR"
    assert response.data["branch_name"] == "API Central"


@pytest.mark.django_db
def test_rest_api_session_writes_require_csrf(api_setup):
    csrf_client = Client(enforce_csrf_checks=True)
    csrf_client.force_login(api_setup["coordinator"])

    response = csrf_client.post(reverse("api:department-list"), {
        "branch": api_setup["branch"].pk,
        "name": "CSRF Protected",
    }, content_type="application/json")

    assert response.status_code == 403
    assert not Department.objects.filter(name="CSRF Protected").exists()


@pytest.mark.django_db
def test_graphql_regional_analytics_are_super_admin_only(client, api_setup):
    query = "{ analyticsSummary { totalYouths totalBranches totalDepartments activeEvents } }"
    client.force_login(api_setup["coordinator"])
    denied = client.post("/graphql/", data=json.dumps({"query": query}), content_type="application/json")
    assert "Regional analytics are restricted" in denied.json()["errors"][0]["message"]

    client.force_login(api_setup["admin"])
    allowed = client.post("/graphql/", data=json.dumps({"query": query}), content_type="application/json")
    assert "errors" not in allowed.json()
    assert allowed.json()["data"]["analyticsSummary"]["totalBranches"] == 2


@pytest.mark.django_db
def test_payment_api_serializes_missing_receipt_as_null(client, api_setup):
    pledge = Pledge.objects.create(
        user=api_setup["youth_user"],
        branch=api_setup["branch"],
        pledge_type=Pledge.PledgeType.PROJECT,
        amount="100.00",
    )
    Payment.objects.create(pledge=pledge, amount="25.00", paid_at=timezone.now())
    client.force_login(api_setup["coordinator"])

    response = client.get(reverse("api:payment-list"))

    assert response.status_code == 200
    assert response.data["results"][0]["receipt_url"] is None