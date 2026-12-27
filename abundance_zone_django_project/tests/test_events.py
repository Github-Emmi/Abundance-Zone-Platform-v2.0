from datetime import timedelta

import pytest
from django.contrib.admin.models import DELETION, LogEntry
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone

from apps.attendance.models import Attendance
from apps.branches.models import Branch
from apps.departments.models import Department
from apps.events.admin import EventAdmin
from apps.events.forms import EventForm
from apps.events.models import RSVP, Event
from apps.youths.models import Youth


@pytest.fixture
def event_setup(db):
    user_model = get_user_model()
    super_admin = user_model.objects.create_superuser(username="event-admin", role="SUPER_ADMIN", password="safe-pass")
    coordinator = user_model.objects.create_user(username="event-coord", role="BRANCH_COORDINATOR", password="safe-pass")
    branch = Branch.objects.create(name="Event North", code="EN-01", coordinator=coordinator)
    other_branch = Branch.objects.create(name="Event South", code="ES-01")
    department = Department.objects.create(branch=branch, name="Worship")
    youth_user = user_model.objects.create_user(username="event-youth", role="YOUTH_MEMBER", branch=branch, department=department)
    Youth.objects.create(user=youth_user, branch=branch, department=department, status=Youth.Status.ACTIVE)
    event = Event.objects.create(
        title="Youth Service Night",
        event_type=Event.EventType.SUNDAY_SERVICE,
        branch=branch,
        starts_at=timezone.now() + timedelta(days=3),
        ends_at=timezone.now() + timedelta(days=3, hours=2),
        status=Event.Status.SCHEDULED,
        capacity=40,
        created_by=super_admin,
    )
    return {"admin": super_admin, "coordinator": coordinator, "branch": branch, "other_branch": other_branch, "department": department, "youth": youth_user, "event": event}


@pytest.mark.django_db
def test_event_admin_shows_real_fields_and_readable_event_title(client, event_setup):
    client.force_login(event_setup["admin"])
    changelist = client.get("/admin/events/event/")
    assert changelist.status_code == 200
    assert b"Youth Service Night" in changelist.content
    assert b"Sunday Service" in changelist.content
    assert b"Event object" not in changelist.content
    assert EventAdmin.list_display


@pytest.mark.django_db
def test_super_admin_events_list_filters_and_keeps_admin_records_link(client, event_setup):
    client.force_login(event_setup["admin"])
    response = client.get(reverse("events:list"), {"q": "Youth", "status": "SCHEDULED", "branch": event_setup["branch"].pk})
    assert response.status_code == 200
    assert b"Youth Service Night" in response.content
    assert b"/admin/events/event/" in response.content
    assert response.context["events"].count() == 1
    body = response.content.decode()
    assert body.count('id="youth-action-modal"') == 1
    assert 'data-record-type="event"' in body
    assert 'data-admin-url="/admin/events/event/' in body
    assert 'data-extra-label="Manage attendance"' in body
    assert 'class="event-results-panel" data-action-table' in body


@pytest.mark.django_db
def test_event_calendar_renders_dashboard_and_htmx_month_navigation(client, event_setup):
    event = event_setup["event"]
    client.force_login(event_setup["admin"])

    params = {"year": event.starts_at.year, "month": event.starts_at.month}
    response = client.get(reverse("events:calendar"), params)

    assert response.status_code == 200
    assert b"Event calendar" in response.content
    assert b"Youth Service Night" in response.content
    assert b"Create event" in response.content
    assert response.context["event_count"] == 1
    assert response.context["rsvp_count"] == 0
    assert b'name="year"' in response.content
    assert b'hx-target="#event-calendar-dashboard"' in response.content
    assert b'hx-push-url="true"' in response.content
    assert b"Apply filters" not in response.content

    partial = client.get(reverse("events:calendar"), params, HTTP_HX_REQUEST="true")
    assert partial.status_code == 200
    assert b'id="event-calendar-dashboard"' in partial.content
    assert b"<!doctype html>" not in partial.content.lower()
    for removed_filter in (b'name="q"', b'name="branch"', b'name="event_type"', b'name="status"'):
        assert removed_filter not in partial.content


@pytest.mark.django_db
def test_past_calendar_month_hides_create_event_action(client, event_setup):
    client.force_login(event_setup["admin"])
    past_month = timezone.localdate() - timedelta(days=40)
    response = client.get(reverse("events:calendar"), {"year": past_month.year, "month": past_month.month})

    assert response.status_code == 200
    assert response.context["can_create_event"] is False
    assert b"Create event" not in response.content
    assert b"/events/new/" not in response.content


@pytest.mark.django_db
def test_event_edit_form_has_department_bulk_select_and_behavior_help(client, event_setup):
    other_department = Department.objects.create(branch=event_setup["other_branch"], name="Outreach")
    client.force_login(event_setup["admin"])
    response = client.get(reverse("events:edit", args=[event_setup["event"].pk]))

    assert response.status_code == 200
    assert b"Select all departments" in response.content
    assert b"Future occurrences are not generated automatically" in response.content
    assert b"Automatically enabled for All branches" in response.content
    assert b"Leave blank to target all eligible roles" in response.content
    assert list(response.context["form"].fields["departments"].queryset) == [event_setup["department"], other_department]


@pytest.mark.django_db
def test_all_branches_is_super_admin_only_and_sets_regional_event(event_setup):
    start = timezone.localtime(timezone.now() + timedelta(days=5)).replace(second=0, microsecond=0)
    data = {
        "title": "Network-wide gathering", "event_type": "SPECIAL_EVENT", "status": "SCHEDULED",
        "branch": "__all__", "starts_at": start.strftime("%Y-%m-%dT%H:%M"),
        "ends_at": "", "venue": "Main Hall", "capacity": "", "target_roles": [], "departments": [],
    }
    admin_form = EventForm(data=data, request_user=event_setup["admin"])
    assert admin_form.is_valid(), admin_form.errors
    assert admin_form.cleaned_data["is_regional"] is True
    assert admin_form.cleaned_data["branch"] is None

    coordinator_form = EventForm(data=data, request_user=event_setup["coordinator"])
    assert not coordinator_form.is_valid()
    assert "branch" in coordinator_form.errors
    assert "__all__" not in [str(value) for value, _ in coordinator_form.fields["branch"].choices]


@pytest.mark.django_db
def test_editing_to_all_branches_updates_existing_event(event_setup):
    event = event_setup["event"]
    event_pk = event.pk
    start = timezone.localtime(event.starts_at).replace(second=0, microsecond=0)
    form = EventForm(data={
        "title": event.title, "description": event.description, "event_type": event.event_type,
        "status": event.status, "branch": "__all__", "starts_at": start.strftime("%Y-%m-%dT%H:%M"),
        "ends_at": "", "venue": event.venue, "capacity": event.capacity,
        "target_roles": [], "departments": [],
    }, instance=event, request_user=event_setup["admin"])

    assert form.is_valid(), form.errors
    updated = form.save()
    assert updated.pk == event_pk
    assert updated.is_regional is True
    assert updated.branch is None
    assert Event.objects.filter(pk=event_pk).count() == 1


@pytest.mark.django_db
def test_capacity_is_optional_until_event_is_completed(event_setup):
    start = timezone.localtime(timezone.now() + timedelta(days=5)).replace(second=0, microsecond=0)
    base_data = {
        "title": "Capacity test", "event_type": "SPECIAL_EVENT", "branch": event_setup["branch"].pk,
        "starts_at": start.strftime("%Y-%m-%dT%H:%M"), "ends_at": "", "capacity": "",
        "target_roles": [], "departments": [],
    }
    scheduled_form = EventForm(data={**base_data, "status": "SCHEDULED"}, request_user=event_setup["admin"])
    assert scheduled_form.is_valid(), scheduled_form.errors

    completed_form = EventForm(data={**base_data, "status": "COMPLETED"}, request_user=event_setup["admin"])
    assert not completed_form.is_valid()
    assert "capacity" in completed_form.errors

    completed_with_capacity = EventForm(data={**base_data, "status": "COMPLETED", "capacity": "40"}, request_user=event_setup["admin"])
    assert completed_with_capacity.is_valid(), completed_with_capacity.errors


@pytest.mark.django_db
def test_event_create_persists_and_detail_shows_fields(client, event_setup):
    client.force_login(event_setup["admin"])
    start = timezone.localtime(timezone.now() + timedelta(days=5)).replace(second=0, microsecond=0)
    end = start + timedelta(hours=2)
    response = client.post(reverse("events:create"), {
        "title": "Regional Youth Summit", "description": "Annual gathering", "event_type": "REGIONAL_MEETING",
        "status": "SCHEDULED", "branch": "__all__", "starts_at": start.strftime("%Y-%m-%dT%H:%M"),
        "ends_at": end.strftime("%Y-%m-%dT%H:%M"), "venue": "Main Hall", "capacity": "",
        "target_roles": ["YOUTH_MEMBER"], "departments": [],
    })
    assert response.status_code == 302
    event = Event.objects.get(title="Regional Youth Summit")
    assert event.is_regional is True
    assert event.branch is None
    assert event.created_by == event_setup["admin"]
    detail = client.get(reverse("events:detail", args=[event.pk]))
    assert detail.status_code == 200
    assert b"Regional Youth Summit" in detail.content


@pytest.mark.django_db
def test_event_form_rejects_end_before_start(event_setup):
    start = timezone.localtime(timezone.now() + timedelta(days=2)).replace(second=0, microsecond=0)
    form = EventForm(data={
        "title": "Invalid timing", "event_type": "BIBLE_STUDY", "status": "DRAFT",
        "branch": event_setup["branch"].pk,
        "starts_at": start.strftime("%Y-%m-%dT%H:%M"),
        "ends_at": (start - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M"),
        "capacity": 10,
    }, request_user=event_setup["admin"])
    assert not form.is_valid()
    assert "ends_at" in form.errors


@pytest.mark.django_db
def test_event_rsvp_status_persists_and_capacity_is_enforced(client, event_setup):
    event = event_setup["event"]
    client.force_login(event_setup["youth"])
    response = client.post(reverse("events:rsvp", args=[event.pk]), {"status": "ATTENDING"})
    assert response.status_code == 302
    assert RSVP.objects.get(event=event, user=event_setup["youth"]).status == RSVP.Status.ATTENDING

    event.capacity = 1
    event.save(update_fields=["capacity"])
    extra = get_user_model().objects.create_user(username="extra-youth", role="YOUTH_MEMBER", branch=event_setup["branch"])
    Youth.objects.create(
        user=extra,
        branch=event_setup["branch"],
        department=event_setup["department"],
        status=Youth.Status.ACTIVE,
    )
    client.force_login(extra)
    full_response = client.post(reverse("events:rsvp", args=[event.pk]), {"status": "ATTENDING"})
    assert full_response.status_code == 409


@pytest.mark.django_db
def test_branch_coordinator_is_scoped_to_own_branch(client, event_setup):
    outside = Event.objects.create(
        title="Other branch event", event_type=Event.EventType.BIBLE_STUDY,
        branch=event_setup["other_branch"], starts_at=timezone.now() + timedelta(days=2),
        created_by=event_setup["admin"], status=Event.Status.SCHEDULED,
    )
    client.force_login(event_setup["coordinator"])
    list_response = client.get(reverse("events:list"))
    assert list_response.status_code == 200
    assert b"Other branch event" not in list_response.content
    calendar_response = client.get(reverse("events:calendar"), {
        "year": outside.starts_at.year,
        "month": outside.starts_at.month,
    })
    assert calendar_response.status_code == 200
    assert b"Other branch event" not in calendar_response.content
    client.raise_request_exception = False
    assert client.get(reverse("events:detail", args=[outside.pk])).status_code == 404


@pytest.mark.django_db
def test_cancelling_event_retains_history(client, event_setup):
    client.force_login(event_setup["admin"])
    response = client.post(reverse("events:cancel", args=[event_setup["event"].pk]), follow=True)
    assert response.status_code == 200
    assert b"data-glass-toast" in response.content
    assert b"data-toast-orb" in response.content
    assert b"data-toast-close" in response.content
    event_setup["event"].refresh_from_db()
    assert event_setup["event"].status == Event.Status.CANCELLED
    assert Event.objects.filter(pk=event_setup["event"].pk).exists()


@pytest.mark.django_db
def test_event_attendance_page_renders_roster_and_saves_status(client, event_setup):
    event = event_setup["event"]
    RSVP.objects.create(event=event, user=event_setup["youth"], status=RSVP.Status.ATTENDING)
    client.force_login(event_setup["admin"])

    response = client.get(reverse("events:attendance", args=[event.pk]))
    assert response.status_code == 200
    assert b"Attendance check-in" in response.content
    assert b"attendance_status_" in response.content
    assert b"Grace" not in response.content
    assert b"event-youth" in response.content

    saved = client.post(reverse("events:attendance", args=[event.pk]), {
        f"attendance_status_{event_setup['youth'].pk}": Attendance.Status.LATE,
    })
    assert saved.status_code == 302
    record = Attendance.objects.get(event=event, user=event_setup["youth"])
    assert record.status == Attendance.Status.LATE
    assert record.checked_in_at is not None
    assert record.recorded_by == event_setup["admin"]


@pytest.mark.django_db
def test_event_attendance_keeps_existing_record_without_rsvp(client, event_setup):
    event = event_setup["event"]
    Attendance.objects.create(
        event=event,
        user=event_setup["youth"],
        status=Attendance.Status.PRESENT,
        checked_in_at=timezone.now(),
        recorded_by=event_setup["admin"],
    )
    client.force_login(event_setup["admin"])

    response = client.get(reverse("events:attendance", args=[event.pk]))
    assert response.status_code == 200
    assert b"event-youth" in response.content
    assert response.context["rsvp_count"] == 0
    assert response.context["present_count"] == 1

    saved = client.post(reverse("events:attendance", args=[event.pk]), {
        f"attendance_status_{event_setup['youth'].pk}": Attendance.Status.ABSENT,
    })
    assert saved.status_code == 302
    record = Attendance.objects.get(event=event, user=event_setup["youth"])
    assert record.status == Attendance.Status.ABSENT
    assert record.checked_in_at is None


@pytest.mark.django_db
def test_youth_member_cannot_manage_event_attendance(client, event_setup):
    client.force_login(event_setup["youth"])
    client.raise_request_exception = False
    response = client.get(reverse("events:attendance", args=[event_setup["event"].pk]))
    assert response.status_code == 403


def test_event_admin_declares_expected_list_fields():
    assert "title" in EventAdmin.list_display
    assert "event_type" in EventAdmin.list_display
    assert "starts_at" in EventAdmin.list_display
    assert "status" in EventAdmin.list_display
    assert "rsvp_count" in EventAdmin.list_display


@pytest.mark.django_db
def test_attendance_admin_shows_readable_user_and_event_fields(client, event_setup):
    Attendance.objects.create(
        event=event_setup["event"],
        user=event_setup["youth"],
        status=Attendance.Status.PRESENT,
        checked_in_at=timezone.now(),
        recorded_by=event_setup["admin"],
    )
    client.force_login(event_setup["admin"])

    response = client.get("/admin/attendance/attendance/")
    assert response.status_code == 200
    body = response.content.decode()
    assert "Youth Service Night" in body
    assert "event-youth" in body
    assert "YOUTH_MEMBER" in body
    assert "Is verified" in body
    assert "Active" in body
    assert "Attendance object" not in body
    assert "Qr token" not in body

    add_form = client.get("/admin/attendance/attendance/add/")
    assert add_form.status_code == 200
    assert 'name="recorded_by"' not in add_form.content.decode()


@pytest.mark.django_db
def test_attendance_summary_uses_recorded_status_and_excludes_excused_from_rate(event_setup):
    from apps.attendance.queries import attendance_queryset, attendance_summary

    Attendance.objects.create(
        event=event_setup["event"],
        user=event_setup["youth"],
        status=Attendance.Status.LATE,
        recorded_by=event_setup["admin"],
    )
    absent_user = get_user_model().objects.create_user(
        username="absent-youth", role="YOUTH_MEMBER", branch=event_setup["branch"]
    )
    excused_user = get_user_model().objects.create_user(
        username="excused-youth", role="YOUTH_MEMBER", branch=event_setup["branch"]
    )
    Attendance.objects.create(event=event_setup["event"], user=absent_user, status=Attendance.Status.ABSENT, recorded_by=event_setup["admin"])
    Attendance.objects.create(event=event_setup["event"], user=excused_user, status=Attendance.Status.EXCUSED, recorded_by=event_setup["admin"])

    summary = attendance_summary(attendance_queryset({"event": str(event_setup["event"].pk)}, include_status=False))

    assert summary["total"] == 3
    assert summary["attended"] == 1
    assert summary["absent"] == 1
    assert summary["excused"] == 1
    assert summary["eligible"] == 2
    assert summary["attendance_rate"] == 50.0


@pytest.mark.django_db
def test_record_attendance_scope_returns_htmx_partial_without_full_page(client, event_setup):
    client.force_login(event_setup["admin"])
    response = client.get(reverse("accounts:attendance_create"), {
        "branch": event_setup["branch"].pk,
        "event": event_setup["event"].pk,
    }, HTTP_HX_REQUEST="true")

    assert response.status_code == 200
    assert b'id="attendance-record-scope"' in response.content
    assert b'hx-target="#attendance-record-workflow"' in response.content
    assert b'<!doctype html>' not in response.content.lower()


@pytest.mark.django_db
def test_bulk_roster_uses_three_column_card_markup_and_three_statuses(client, event_setup):
    client.force_login(event_setup["admin"])
    response = client.get(reverse("accounts:attendance_bulk_record"), {"event": event_setup["event"].pk})

    assert response.status_code == 200
    assert b"xl:grid-cols-3" in response.content
    assert b">Present</option>" in response.content
    assert b">Absent</option>" in response.content
    assert b">Excused</option>" in response.content


@pytest.mark.django_db
def test_duplicate_individual_attendance_shows_edit_link_and_glass_close(client, event_setup):
    record = Attendance.objects.create(
        event=event_setup["event"], user=event_setup["youth"],
        status=Attendance.Status.PRESENT, recorded_by=event_setup["admin"],
    )
    client.force_login(event_setup["admin"])

    response = client.post(reverse("accounts:attendance_create"), {
        "branch": str(event_setup["branch"].pk),
        "event": str(event_setup["event"].pk),
        "user": str(event_setup["youth"].pk),
        "status": Attendance.Status.LATE,
        "checked_in_at": "",
        "checked_out_at": "",
        "method": "manual",
    })

    assert response.status_code == 200
    body = response.content.decode()
    assert "Attendance has already been recorded" in body
    assert reverse("accounts:attendance_edit", args=[record.pk]) in body
    assert 'data-glass-toast' in body
    assert 'data-toast-close' in body


@pytest.mark.django_db
def test_fully_recorded_bulk_roster_shows_edit_link(client, event_setup):
    Attendance.objects.create(
        event=event_setup["event"], user=event_setup["youth"],
        status=Attendance.Status.PRESENT, recorded_by=event_setup["admin"],
    )
    client.force_login(event_setup["admin"])

    response = client.get(reverse("accounts:attendance_bulk_record"), {"event": event_setup["event"].pk})

    assert response.status_code == 200
    body = response.content.decode()
    assert "Bulk attendance has already been recorded" in body
    assert "Edit bulk attendance records" in body
    assert f'/attendance/?event={event_setup["event"].pk}' in body


@pytest.mark.django_db
def test_attendance_dashboard_lists_records_and_returns_htmx_partial(client, event_setup):
    Attendance.objects.create(
        event=event_setup["event"],
        user=event_setup["youth"],
        status=Attendance.Status.PRESENT,
        checked_in_at=timezone.now(),
        recorded_by=event_setup["admin"],
    )
    client.force_login(event_setup["admin"])

    response = client.get(reverse("accounts:admin_attendance"), {"q": "Youth Service"})
    assert response.status_code == 200
    assert b"Attendance Management" in response.content
    assert b"Open attendance records" in response.content
    assert b"/admin/attendance/attendance/" in response.content
    assert b"Youth Service Night" in response.content
    assert response.context["summary"]["total"] == 1

    partial = client.get(reverse("accounts:admin_attendance"), {"q": "Youth Service"}, HTTP_HX_REQUEST="true")
    assert partial.status_code == 200
    assert b'id="attendance-dashboard-content"' in partial.content
    assert b"<!doctype html>" not in partial.content.lower()


@pytest.mark.django_db
def test_attendance_dashboard_crud_is_audited(client, event_setup):
    client.force_login(event_setup["admin"])
    create_url = reverse("accounts:attendance_create")
    created = client.post(create_url, {
        "event": event_setup["event"].pk,
        "user": event_setup["youth"].pk,
        "status": Attendance.Status.LATE,
        "checked_in_at": "",
        "checked_out_at": "",
        "method": "manual",
    })
    assert created.status_code == 302
    record = Attendance.objects.get(event=event_setup["event"], user=event_setup["youth"])
    assert record.checked_in_at is not None
    assert record.recorded_by == event_setup["admin"]
    assert LogEntry.objects.filter(object_id=str(record.pk), action_flag=1).exists()

    edited = client.post(reverse("accounts:attendance_edit", args=[record.pk]), {
        "event": event_setup["event"].pk,
        "user": event_setup["youth"].pk,
        "status": Attendance.Status.ABSENT,
        "checked_in_at": "",
        "checked_out_at": "",
        "method": "manual",
    })
    assert edited.status_code == 302
    record.refresh_from_db()
    assert record.status == Attendance.Status.ABSENT
    assert LogEntry.objects.filter(object_id=str(record.pk), action_flag=2).exists()

    deleted = client.post(reverse("accounts:attendance_delete", args=[record.pk]))
    assert deleted.status_code == 302
    assert not Attendance.objects.filter(pk=record.pk).exists()
    assert LogEntry.objects.filter(object_repr__contains="Youth Service Night", action_flag=DELETION).exists()


@pytest.mark.django_db
def test_attendance_bulk_update_sets_status_timestamp_and_audit(client, event_setup):
    first = Attendance.objects.create(
        event=event_setup["event"], user=event_setup["youth"],
        status=Attendance.Status.ABSENT, recorded_by=event_setup["admin"],
    )
    second_user = get_user_model().objects.create_user(
        username="bulk-youth", role="YOUTH_MEMBER", branch=event_setup["branch"]
    )
    second = Attendance.objects.create(
        event=event_setup["event"], user=second_user,
        status=Attendance.Status.PENDING_CHECK_IN, recorded_by=event_setup["admin"],
    )
    client.force_login(event_setup["admin"])

    response = client.post(reverse("accounts:attendance_bulk_update"), {
        "status": Attendance.Status.LATE,
        "records": [first.pk, second.pk],
    })

    assert response.status_code == 302
    first.refresh_from_db()
    second.refresh_from_db()
    assert first.status == second.status == Attendance.Status.LATE
    assert first.checked_in_at is not None and second.checked_in_at is not None
    assert first.recorded_by == second.recorded_by == event_setup["admin"]
    assert LogEntry.objects.filter(object_id__in=[str(first.pk), str(second.pk)], action_flag=2).count() == 2


@pytest.mark.django_db
def test_attendance_bulk_update_rejects_invalid_status_without_changes(client, event_setup):
    record = Attendance.objects.create(
        event=event_setup["event"], user=event_setup["youth"],
        status=Attendance.Status.ABSENT, recorded_by=event_setup["admin"],
    )
    client.force_login(event_setup["admin"])

    response = client.post(reverse("accounts:attendance_bulk_update"), {
        "status": "NOT_A_STATUS",
        "records": [record.pk],
    })

    assert response.status_code == 302
    record.refresh_from_db()
    assert record.status == Attendance.Status.ABSENT


@pytest.mark.django_db
def test_bulk_record_roster_is_branch_scoped_and_excludes_existing_attendance(client, event_setup):
    Attendance.objects.create(
        event=event_setup["event"], user=event_setup["youth"],
        status=Attendance.Status.PRESENT, recorded_by=event_setup["admin"],
    )
    local_user = get_user_model().objects.create_user(
        username="eligible-local", role="YOUTH_MEMBER", branch=event_setup["branch"], department=event_setup["department"]
    )
    Youth.objects.create(user=local_user, branch=event_setup["branch"], department=event_setup["department"], status=Youth.Status.ACTIVE)
    remote_department = Department.objects.create(branch=event_setup["other_branch"], name="Remote Worship")
    remote_user = get_user_model().objects.create_user(
        username="ineligible-remote", role="YOUTH_MEMBER", branch=event_setup["other_branch"], department=remote_department
    )
    Youth.objects.create(user=remote_user, branch=event_setup["other_branch"], department=remote_department, status=Youth.Status.ACTIVE)
    client.force_login(event_setup["admin"])

    response = client.get(reverse("accounts:attendance_bulk_record"), {"branch": event_setup["branch"].pk, "event": event_setup["event"].pk})
    body = response.content.decode()

    assert response.status_code == 200
    assert "eligible-local" in body
    assert "event-youth" not in body
    assert "ineligible-remote" not in body


@pytest.mark.django_db
def test_record_form_branch_scope_filters_event_choices(client, event_setup):
    regional = Event.objects.create(
        title="Regional gathering", event_type=Event.EventType.REGIONAL_MEETING,
        is_regional=True, starts_at=timezone.now() + timedelta(days=4),
        created_by=event_setup["admin"], status=Event.Status.SCHEDULED,
    )
    remote = Event.objects.create(
        title="Remote branch gathering", event_type=Event.EventType.BIBLE_STUDY,
        branch=event_setup["other_branch"], starts_at=timezone.now() + timedelta(days=4),
        created_by=event_setup["admin"], status=Event.Status.SCHEDULED,
    )
    client.force_login(event_setup["admin"])

    scoped = client.get(reverse("accounts:attendance_create"), {"branch": event_setup["branch"].pk})
    event_choices = list(scoped.context["form"].fields["event"].queryset)
    all_branches = client.get(reverse("accounts:attendance_create"), {"branch": "all"})
    all_event_choices = list(all_branches.context["form"].fields["event"].queryset)

    assert event_setup["event"] in event_choices
    assert regional in event_choices
    assert remote not in event_choices
    assert remote in all_event_choices
    assert regional in all_event_choices


@pytest.mark.django_db
def test_bulk_record_applies_per_youth_status_and_shared_times(client, event_setup):
    department = event_setup["department"]
    youths = [event_setup["youth"]]
    for username in ("bulk-absent", "bulk-excused"):
        user = get_user_model().objects.create_user(
            username=username, role="YOUTH_MEMBER", branch=event_setup["branch"], department=department,
        )
        youths.append(user)
        Youth.objects.create(user=user, branch=event_setup["branch"], department=department, status=Youth.Status.ACTIVE)
    event = Event.objects.create(
        title="Regional bulk event", event_type=Event.EventType.REGIONAL_MEETING,
        is_regional=True, starts_at=timezone.now() + timedelta(days=4),
        created_by=event_setup["admin"], status=Event.Status.SCHEDULED,
    )
    client.force_login(event_setup["admin"])

    response = client.post(reverse("accounts:attendance_bulk_record"), {
        "branch": "all",
        "event": event.pk,
        "users": [youth.pk for youth in youths],
        f"attendance_status_{youths[0].pk}": Attendance.Status.PRESENT,
        f"attendance_status_{youths[1].pk}": Attendance.Status.ABSENT,
        f"attendance_status_{youths[2].pk}": Attendance.Status.EXCUSED,
        "checked_in_at": "2026-12-24T10:00",
        "checked_out_at": "2026-12-24T11:00",
        "method": "manual",
    })

    assert response.status_code == 302
    present = Attendance.objects.get(event=event, user=youths[0])
    absent = Attendance.objects.get(event=event, user=youths[1])
    excused = Attendance.objects.get(event=event, user=youths[2])
    assert present.status == Attendance.Status.PRESENT
    assert absent.status == Attendance.Status.ABSENT
    assert excused.status == Attendance.Status.EXCUSED
    assert present.checked_in_at is not None
    assert present.checked_out_at is not None
    assert absent.checked_in_at is None and absent.checked_out_at is None
    assert excused.checked_in_at is None and excused.checked_out_at is None
    assert {present.method, absent.method, excused.method} == {"manual"}


@pytest.mark.django_db
def test_bulk_record_creates_attendance_and_admin_audit(client, event_setup):
    client.force_login(event_setup["admin"])

    response = client.post(reverse("accounts:attendance_bulk_record"), {
        "event": event_setup["event"].pk,
        "status": Attendance.Status.LATE,
        "users": [event_setup["youth"].pk],
    })

    assert response.status_code == 302
    record = Attendance.objects.get(event=event_setup["event"], user=event_setup["youth"])
    assert record.status == Attendance.Status.LATE
    assert record.checked_in_at is not None
    assert record.recorded_by == event_setup["admin"]
    assert LogEntry.objects.filter(object_id=str(record.pk), action_flag=1).exists()

    duplicate = client.post(reverse("accounts:attendance_bulk_record"), {
        "event": event_setup["event"].pk,
        "status": Attendance.Status.PRESENT,
        "users": [event_setup["youth"].pk],
    })
    assert duplicate.status_code == 302
    assert Attendance.objects.filter(event=event_setup["event"], user=event_setup["youth"]).count() == 1


@pytest.mark.django_db
def test_new_attendance_page_bulk_record_applies_branch_status_times_and_method(client, event_setup):
    absent_user = get_user_model().objects.create_user(
        username="new-bulk-absent", role="YOUTH_MEMBER",
        branch=event_setup["branch"], department=event_setup["department"],
    )
    Youth.objects.create(user=absent_user, branch=event_setup["branch"], department=event_setup["department"], status=Youth.Status.ACTIVE)
    excused_user = get_user_model().objects.create_user(
        username="new-bulk-excused", role="YOUTH_MEMBER",
        branch=event_setup["branch"], department=event_setup["department"],
    )
    Youth.objects.create(user=excused_user, branch=event_setup["branch"], department=event_setup["department"], status=Youth.Status.ACTIVE)
    client.force_login(event_setup["admin"])

    response = client.post(reverse("accounts:attendance_create"), {
        "branch": "all",
        "event": event_setup["event"].pk,
        "bulk_user": [absent_user.pk, excused_user.pk],
        f"attendance_status_{absent_user.pk}": Attendance.Status.ABSENT,
        f"attendance_status_{excused_user.pk}": Attendance.Status.EXCUSED,
        "checked_in_at": "2026-12-24T10:00",
        "checked_out_at": "2026-12-24T11:00",
        "method": "tablet",
    })

    assert response.status_code == 302
    absent = Attendance.objects.get(event=event_setup["event"], user=absent_user)
    excused = Attendance.objects.get(event=event_setup["event"], user=excused_user)
    assert absent.status == Attendance.Status.ABSENT
    assert excused.status == Attendance.Status.EXCUSED
    assert absent.checked_in_at is None and absent.checked_out_at is None
    assert excused.checked_in_at is None and excused.checked_out_at is None
    assert absent.method == excused.method == "tablet"
    assert LogEntry.objects.filter(object_id=str(absent.pk), action_flag=1).exists()


@pytest.mark.django_db
def test_attendance_dashboard_export_applies_filters(client, event_setup):
    Attendance.objects.create(
        event=event_setup["event"], user=event_setup["youth"],
        status=Attendance.Status.PRESENT, recorded_by=event_setup["admin"],
    )
    client.force_login(event_setup["admin"])
    response = client.get(reverse("accounts:attendance_export"), {"event": event_setup["event"].pk})

    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/csv")
    assert b"Username" in response.content
    assert b"event-youth" in response.content
    assert b"Youth Service Night" in response.content


@pytest.mark.django_db
def test_attendance_dashboard_and_mutations_are_super_admin_only(client, event_setup):
    client.force_login(event_setup["youth"])
    client.raise_request_exception = False
    dashboard = client.get(reverse("accounts:admin_attendance"))
    record = Attendance.objects.create(
        event=event_setup["event"], user=event_setup["youth"],
        status=Attendance.Status.PRESENT, recorded_by=event_setup["admin"],
    )
    create = client.post(reverse("accounts:attendance_create"), {})
    delete = client.post(reverse("accounts:attendance_delete", args=[record.pk]))

    assert dashboard.status_code == 403
    assert create.status_code == 403
    assert delete.status_code == 403
    assert Attendance.objects.filter(pk=record.pk).exists()
