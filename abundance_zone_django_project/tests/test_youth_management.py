import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.branches.models import Branch
from apps.departments.models import Department
from apps.youths.models import Youth


@pytest.fixture
def youth_org(db):
    user_model = get_user_model()
    branch = Branch.objects.create(name="North Branch", code="NB-01")
    other_branch = Branch.objects.create(name="South Branch", code="SB-01")
    department = Department.objects.create(branch=branch, name="Worship")
    other_department = Department.objects.create(branch=other_branch, name="Outreach")
    youth_user = user_model.objects.create_user(
        username="grace.member", first_name="Grace", last_name="Member",
        email="grace@example.com", password="safe-test-pass", role="YOUTH_MEMBER", phone="5551001",
    )
    youth = Youth.objects.create(
        user=youth_user, branch=branch, department=department,
        status=Youth.Status.ACTIVE, gender="FEMALE", engagement_score=82, risk_score=15,
    )
    return {"branch": branch, "other_branch": other_branch, "department": department, "other_department": other_department, "youth": youth}


@pytest.fixture
def super_admin(db):
    return get_user_model().objects.create_user(username="youth-admin", role="SUPER_ADMIN", password="safe-test-pass")


@pytest.mark.django_db
def test_youth_list_has_working_super_admin_filters_and_admin_shortcut(client, youth_org, super_admin):
    client.force_login(super_admin)
    response = client.get(reverse("youths:list"), {"q": "Grace", "branch": youth_org["branch"].pk, "status": "ACTIVE"})

    assert response.status_code == 200
    assert b"Grace Member" in response.content
    assert b"Open youth records" in response.content
    assert b"/admin/youths/youth/" in response.content
    assert list(response.context["youths"]) == [youth_org["youth"]]

    not_found = client.get(reverse("youths:list"), {"q": "not-a-real-youth"})
    assert b"No youth profiles found" in not_found.content


@pytest.mark.django_db
def test_youth_create_creates_linked_account_and_profile(client, youth_org, super_admin):
    client.force_login(super_admin)
    response = client.post(reverse("youths:create"), {
        "first_name": "Miriam",
        "last_name": "Okafor",
        "email": "miriam@example.com",
        "phone": "5552002",
        "username": "miriam.okafor",
        "branch": youth_org["branch"].pk,
        "department": youth_org["department"].pk,
        "status": "PENDING",
        "gender": "FEMALE",
        "date_of_birth": "2008-07-14",
        "address": "Central District",
        "is_worker": "on",
        "engagement_score": "0",
        "risk_score": "0",
    })

    assert response.status_code == 302
    youth = Youth.objects.get(user__username="miriam.okafor")
    assert youth.user.role == "YOUTH_MEMBER"
    assert youth.user.has_usable_password() is False
    assert youth.address == "Central District"


@pytest.mark.django_db
def test_youth_form_rejects_department_from_another_branch(client, youth_org, super_admin):
    client.force_login(super_admin)
    response = client.post(reverse("youths:create"), {
        "first_name": "Wrong", "last_name": "Branch", "username": "wrong.branch",
        "branch": youth_org["branch"].pk, "department": youth_org["other_department"].pk,
        "status": "ACTIVE", "engagement_score": "0", "risk_score": "0",
    })

    assert response.status_code == 200
    assert b"belonging to the selected branch" in response.content
    assert not get_user_model().objects.filter(username="wrong.branch").exists()


@pytest.mark.django_db
def test_youth_edit_and_archive_preserve_profile_record(client, youth_org, super_admin):
    client.force_login(super_admin)
    youth = youth_org["youth"]
    updated = client.post(reverse("youths:edit", args=[youth.pk]), {
        "first_name": "Grace", "last_name": "Member", "email": "grace@example.com",
        "phone": "5551001", "username": "grace.member", "branch": youth_org["branch"].pk,
        "department": youth_org["department"].pk, "status": "AT_RISK", "gender": "FEMALE",
        "address": "Changed address", "engagement_score": "40", "risk_score": "80",
    })
    assert updated.status_code == 302
    youth.refresh_from_db()
    assert youth.status == Youth.Status.AT_RISK
    assert youth.address == "Changed address"

    archived = client.post(reverse("youths:archive", args=[youth.pk]))
    assert archived.status_code == 302
    youth.refresh_from_db()
    assert youth.status == Youth.Status.ARCHIVED
    assert Youth.objects.filter(pk=youth.pk).exists()


@pytest.mark.django_db
def test_youth_csv_export_obeys_active_filters(client, youth_org, super_admin):
    client.force_login(super_admin)
    response = client.get(reverse("youths:export"), {"branch": youth_org["branch"].pk, "status": "ACTIVE"})

    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/csv")
    assert b"Grace" in response.content
    assert b"South Branch" not in response.content


@pytest.mark.django_db
def test_youth_dashboard_denies_non_super_admin(client, youth_org):
    client.force_login(youth_org["youth"].user)
    client.raise_request_exception = False
    response = client.get(reverse("youths:list"))
    assert response.status_code == 403


@pytest.mark.django_db
def test_stale_youth_photo_uses_initials_without_emitting_missing_media_url(client, youth_org, super_admin):
    youth = youth_org["youth"]
    youth.photo.name = "youths/photos/does-not-exist.webp"
    youth.save(update_fields=["photo"])
    assert not youth.photo_is_available

    client.force_login(super_admin)
    response = client.get(reverse("youths:list"))
    assert response.status_code == 200
    assert b"does-not-exist.webp" not in response.content
    assert b"GM" in response.content


@pytest.mark.django_db
def test_youth_list_register_and_archive_actions_are_grouped(client, youth_org, super_admin):
    client.force_login(super_admin)
    response = client.get(reverse("youths:list"))
    body = response.content.decode()
    assert response.status_code == 200
    assert abs(body.index("Register youth") - body.index("Archive selected")) < 400
    assert "youth-action-trigger" in body
    assert "aria-labelledby=\"youth-action-title\"" in body
    assert body.count('id="youth-action-modal"') == 1


@pytest.mark.django_db
def test_youth_list_includes_single_shared_action_modal(client, youth_org, super_admin):
    client.force_login(super_admin)
    response = client.get(reverse("youths:list"))
    body = response.content.decode()
    assert body.count('id="youth-action-modal"') == 1
    assert "data-profile-url=\"/youths/" in body
    assert "data-edit-url=\"/youths/" in body
    assert "data-archive-url=\"/youths/" in body


@pytest.mark.django_db
def test_youth_list_uses_initials_for_missing_photo_without_requesting_media(client, youth_org, super_admin):
    youth_org["youth"].photo.name = "youths/photos/missing-profile.webp"
    youth_org["youth"].save(update_fields=["photo"])
    assert youth_org["youth"].photo_is_available is False

    client.force_login(super_admin)
    response = client.get(reverse("youths:list"))

    assert response.status_code == 200
    assert b"missing-profile.webp" not in response.content
    assert b"GM" in response.content


@pytest.mark.django_db
def test_youth_results_keep_register_action_next_to_bulk_archive(client, youth_org, super_admin):
    client.force_login(super_admin)
    response = client.get(reverse("youths:list"))

    assert response.status_code == 200
    body = response.content.decode()
    register_index = body.index("Register youth")
    archive_index = body.index("Archive selected")
    assert abs(register_index - archive_index) < 400


@pytest.mark.django_db
def test_youth_rows_open_glass_action_modal_trigger(client, youth_org, super_admin):
    client.force_login(super_admin)
    response = client.get(reverse("youths:list"))

    assert response.status_code == 200
    assert b"youth-action-trigger" in response.content
    assert b"data-admin-url=\"/admin/youths/youth/" in response.content
    assert b"youth-action-modal" in response.content
    assert b"Related records" not in response.content
