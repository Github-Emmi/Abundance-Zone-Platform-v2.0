import json

from django.contrib.admin.models import CHANGE, ADDITION, LogEntry
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q

from apps.branches.models import Branch
from apps.departments.models import Department

from .models import User


AUDITED_FIELDS = ("role", "branch_id", "department_id", "is_active", "is_verified")


def user_state(user):
    return {field: getattr(user, field) for field in AUDITED_FIELDS}


def log_user_change(actor, target, action, before=None):
    after = user_state(target)
    LogEntry.objects.create(
        user=actor,
        content_type=ContentType.objects.get_for_model(User),
        object_id=str(target.pk),
        object_repr=str(target)[:200],
        action_flag=ADDITION if action == "created" else CHANGE,
        change_message=json.dumps({"action": action, "before": before, "after": after}, sort_keys=True),
    )


@transaction.atomic
def save_managed_user(actor, form):
    user = form.save(commit=False)
    old_user = None
    before = None
    if user.pk:
        active_admins = list(
            User.objects.select_for_update()
            .filter(Q(role=User.Role.SUPER_ADMIN) | Q(is_superuser=True), is_active=True)
            .order_by("pk")
        )
        old_user = User.objects.select_for_update().get(pk=user.pk)
        before = user_state(old_user)
        if old_user.is_superuser and user.role != old_user.role:
            raise ValidationError("Django superuser roles must be managed through Django admin.")
        removing_admin = (
            old_user.is_active
            and (old_user.role == User.Role.SUPER_ADMIN or old_user.is_superuser)
            and user.role != User.Role.SUPER_ADMIN
            and not user.is_superuser
        )
        if actor.pk == old_user.pk and removing_admin:
            raise ValidationError("You cannot remove your own Super Admin access.")
        if removing_admin and len(active_admins) <= 1:
            raise ValidationError("The last active Super Admin cannot be demoted.")

    target_branch = None
    target_department = None
    if user.role == User.Role.BRANCH_COORDINATOR and user.branch_id:
        target_branch = Branch.objects.select_for_update().get(pk=user.branch_id)
        if target_branch.coordinator_id and target_branch.coordinator_id != user.pk:
            raise ValidationError({"branch": "This branch already has a coordinator. Reassign it from Branch Management first."})
    if user.role == User.Role.DEPARTMENT_LEADER and user.department_id:
        target_department = Department.objects.select_for_update().get(pk=user.department_id)
        if target_department.leader_id and target_department.leader_id != user.pk:
            raise ValidationError({"department": "This department already has a leader assigned."})
        if target_department.branch_id != user.branch_id:
            raise ValidationError({"department": "The selected department belongs to a different branch."})

    if not user.is_superuser:
        user.is_staff = user.role == User.Role.SUPER_ADMIN
    user.save()
    form.save_m2m()

    if old_user and old_user.branch_id and (
        old_user.role == User.Role.BRANCH_COORDINATOR
        and (user.role != User.Role.BRANCH_COORDINATOR or user.branch_id != old_user.branch_id)
    ):
        Branch.objects.filter(pk=old_user.branch_id, coordinator_id=user.pk).update(coordinator=None)
    if old_user and old_user.role == User.Role.DEPARTMENT_LEADER and (
        user.role != User.Role.DEPARTMENT_LEADER or user.department_id != old_user.department_id
    ):
        Department.objects.filter(leader_id=user.pk).exclude(pk=user.department_id).update(leader=None)

    if target_branch:
        target_branch.coordinator = user
        target_branch.save(update_fields=["coordinator"])
    if target_department:
        Department.objects.filter(leader_id=user.pk).exclude(pk=target_department.pk).update(leader=None)
        target_department.leader = user
        target_department.save(update_fields=["leader"])

    log_user_change(actor, user, "created" if old_user is None else "updated", before)
    return user


@transaction.atomic
def toggle_user_active(actor, target_id):
    active_admins = list(
        User.objects.select_for_update()
        .filter(Q(role=User.Role.SUPER_ADMIN) | Q(is_superuser=True), is_active=True)
        .order_by("pk")
    )
    user = User.objects.select_for_update().get(pk=target_id)
    if user.is_superuser:
        raise ValidationError("Django superuser accounts cannot be deactivated here.")
    if user.pk == actor.pk and user.is_active:
        raise ValidationError("You cannot deactivate your own account.")
    if user.is_active and user.role == User.Role.SUPER_ADMIN and len(active_admins) <= 1:
        raise ValidationError("The last active Super Admin cannot be deactivated.")
    if user.is_active and user.role == User.Role.BRANCH_COORDINATOR and Branch.objects.filter(coordinator=user).exists():
        raise ValidationError("Reassign this user's branch before deactivating the coordinator account.")
    if user.is_active and user.role == User.Role.DEPARTMENT_LEADER and Department.objects.filter(leader=user).exists():
        raise ValidationError("Reassign this user's department before deactivating the leader account.")

    before = user_state(user)
    user.is_active = not user.is_active
    user.save(update_fields=["is_active"])
    log_user_change(actor, user, "activated" if user.is_active else "deactivated", before)
    return user