from django.db.models import Q

from apps.accounts.decorators import effective_role
from apps.attendance.models import Attendance
from apps.branches.models import Branch
from apps.departments.models import Department
from apps.events.models import Event
from apps.finance.models import Payment, Pledge, Transaction
from apps.youths.models import Youth


def branch_queryset_for(user):
    role = effective_role(user)
    if role == "SUPER_ADMIN":
        return Branch.objects.all()
    if role == "BRANCH_COORDINATOR":
        return Branch.objects.filter(coordinator=user)
    if role == "DEPARTMENT_LEADER":
        return Branch.objects.filter(departments__leader=user).distinct()
    if role == "YOUTH_MEMBER":
        return Branch.objects.filter(youths__user=user).distinct()
    return Branch.objects.none()


def department_queryset_for(user):
    role = effective_role(user)
    if role == "SUPER_ADMIN":
        return Department.objects.all()
    if role == "BRANCH_COORDINATOR":
        return Department.objects.filter(branch__in=branch_queryset_for(user))
    if role == "DEPARTMENT_LEADER":
        return Department.objects.filter(leader=user)
    if role == "YOUTH_MEMBER":
        return Department.objects.filter(youths__user=user)
    return Department.objects.none()


def youth_queryset_for(user):
    role = effective_role(user)
    if role == "SUPER_ADMIN":
        return Youth.objects.all()
    if role == "BRANCH_COORDINATOR":
        return Youth.objects.filter(branch__in=branch_queryset_for(user))
    if role == "DEPARTMENT_LEADER":
        return Youth.objects.filter(department__in=department_queryset_for(user))
    if role == "YOUTH_MEMBER":
        return Youth.objects.filter(user=user)
    return Youth.objects.none()


def event_queryset_for(user):
    role = effective_role(user)
    if role == "SUPER_ADMIN":
        return Event.objects.all()
    if role == "BRANCH_COORDINATOR":
        return Event.objects.filter(Q(branch__in=branch_queryset_for(user)) | Q(is_regional=True))
    if role == "DEPARTMENT_LEADER":
        return Event.objects.filter(
            Q(branch__in=branch_queryset_for(user)) | Q(is_regional=True),
            Q(departments__in=department_queryset_for(user)) | Q(departments__isnull=True),
        ).distinct()
    if role == "YOUTH_MEMBER":
        return Event.objects.filter(
            Q(branch__in=branch_queryset_for(user)) | Q(is_regional=True),
            is_active=True,
        ).distinct()
    return Event.objects.none()


def attendance_queryset_for(user):
    role = effective_role(user)
    if role == "SUPER_ADMIN":
        return Attendance.objects.all()
    if role == "BRANCH_COORDINATOR":
        return Attendance.objects.filter(event__branch__in=branch_queryset_for(user))
    if role == "DEPARTMENT_LEADER":
        return Attendance.objects.filter(
            event__departments__in=department_queryset_for(user),
        ).distinct()
    if role == "YOUTH_MEMBER":
        return Attendance.objects.filter(user=user)
    return Attendance.objects.none()


def pledge_queryset_for(user):
    role = effective_role(user)
    if role == "SUPER_ADMIN":
        return Pledge.objects.all()
    if role == "BRANCH_COORDINATOR":
        return Pledge.objects.filter(branch__in=branch_queryset_for(user))
    if role in ("DEPARTMENT_LEADER", "YOUTH_MEMBER"):
        return Pledge.objects.filter(user=user)
    return Pledge.objects.none()


def payment_queryset_for(user):
    return Payment.objects.filter(pledge__in=pledge_queryset_for(user))


def transaction_queryset_for(user):
    role = effective_role(user)
    if role == "SUPER_ADMIN":
        return Transaction.objects.all()
    if role == "BRANCH_COORDINATOR":
        return Transaction.objects.filter(branch__in=branch_queryset_for(user))
    return Transaction.objects.none()