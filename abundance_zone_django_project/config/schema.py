import graphene
from graphql import GraphQLError

from apps.accounts.decorators import effective_role
from apps.api.scopes import (
    attendance_queryset_for,
    branch_queryset_for,
    department_queryset_for,
    event_queryset_for,
    youth_queryset_for,
)
from apps.branches.models import Branch
from apps.departments.models import Department
from apps.events.models import Event
from apps.youths.models import Youth


def authenticated_user(info):
    user = getattr(info.context, "user", None)
    if not user or not user.is_authenticated:
        raise GraphQLError("Authentication is required for this query.")
    return user


def bounded_limit(value):
    return min(max(value or 50, 1), 100)


class BranchType(graphene.ObjectType):
    id = graphene.ID(required=True)
    name = graphene.String(required=True)
    code = graphene.String(required=True)
    address = graphene.String()
    is_active = graphene.Boolean(required=True)
    coordinator_name = graphene.String()
    youth_count = graphene.Int(required=True)
    department_count = graphene.Int(required=True)

    def resolve_coordinator_name(branch, info):
        if not branch.coordinator_id:
            return None
        return branch.coordinator.get_full_name() or branch.coordinator.username

    def resolve_youth_count(branch, info):
        return branch.youths.exclude(status=Youth.Status.ARCHIVED).count()

    def resolve_department_count(branch, info):
        return branch.departments.filter(is_active=True).count()


class DepartmentType(graphene.ObjectType):
    id = graphene.ID(required=True)
    name = graphene.String(required=True)
    description = graphene.String()
    branch_id = graphene.ID(required=True)
    branch_name = graphene.String(required=True)
    leader_name = graphene.String()
    is_active = graphene.Boolean(required=True)
    member_count = graphene.Int(required=True)

    def resolve_branch_id(department, info):
        return department.branch_id

    def resolve_branch_name(department, info):
        return department.branch.name

    def resolve_leader_name(department, info):
        if not department.leader_id:
            return None
        return department.leader.get_full_name() or department.leader.username

    def resolve_member_count(department, info):
        return department.youths.count()


class YouthType(graphene.ObjectType):
    id = graphene.ID(required=True)
    user_id = graphene.ID(required=True)
    full_name = graphene.String(required=True)
    status = graphene.String(required=True)
    branch_id = graphene.ID(required=True)
    branch_name = graphene.String(required=True)
    department_id = graphene.ID(required=True)
    department_name = graphene.String(required=True)
    joined_at = graphene.Date(required=True)
    engagement_score = graphene.Float(required=True)
    risk_score = graphene.Float(required=True)

    def resolve_user_id(youth, info):
        return youth.user_id

    def resolve_full_name(youth, info):
        return youth.user.get_full_name() or youth.user.username

    def resolve_branch_id(youth, info):
        return youth.branch_id

    def resolve_branch_name(youth, info):
        return youth.branch.name

    def resolve_department_id(youth, info):
        return youth.department_id

    def resolve_department_name(youth, info):
        return youth.department.name


class EventType(graphene.ObjectType):
    id = graphene.ID(required=True)
    title = graphene.String(required=True)
    event_type = graphene.String(required=True)
    status = graphene.String(required=True)
    starts_at = graphene.DateTime(required=True)
    ends_at = graphene.DateTime()
    branch_id = graphene.ID()
    branch_name = graphene.String()
    is_regional = graphene.Boolean(required=True)
    rsvp_count = graphene.Int(required=True)

    def resolve_branch_id(event, info):
        return event.branch_id

    def resolve_branch_name(event, info):
        return event.branch.name if event.branch_id else None

    def resolve_rsvp_count(event, info):
        return event.rsvps.count()


class AttendanceType(graphene.ObjectType):
    id = graphene.ID(required=True)
    event_id = graphene.ID(required=True)
    event_title = graphene.String(required=True)
    user_id = graphene.ID(required=True)
    user_name = graphene.String(required=True)
    status = graphene.String(required=True)
    checked_in_at = graphene.DateTime()

    def resolve_event_id(record, info):
        return record.event_id

    def resolve_event_title(record, info):
        return record.event.title

    def resolve_user_id(record, info):
        return record.user_id

    def resolve_user_name(record, info):
        return record.user.get_full_name() or record.user.username


class AnalyticsSummaryType(graphene.ObjectType):
    total_youths = graphene.Int(required=True)
    total_branches = graphene.Int(required=True)
    total_departments = graphene.Int(required=True)
    active_events = graphene.Int(required=True)


class Query(graphene.ObjectType):
    health = graphene.String()
    branches = graphene.List(BranchType, active=graphene.Boolean(), limit=graphene.Int(default_value=50))
    branch = graphene.Field(BranchType, id=graphene.ID(required=True))
    departments = graphene.List(
        DepartmentType,
        branch_id=graphene.ID(),
        active=graphene.Boolean(),
        limit=graphene.Int(default_value=50),
    )
    youths = graphene.List(
        YouthType,
        branch_id=graphene.ID(),
        department_id=graphene.ID(),
        status=graphene.String(),
        limit=graphene.Int(default_value=50),
    )
    events = graphene.List(
        EventType,
        branch_id=graphene.ID(),
        status=graphene.String(),
        limit=graphene.Int(default_value=50),
    )
    attendance_records = graphene.List(
        AttendanceType,
        event_id=graphene.ID(),
        limit=graphene.Int(default_value=50),
    )
    analytics_summary = graphene.Field(AnalyticsSummaryType)

    def resolve_health(root, info):
        return "ok"

    def resolve_branches(root, info, active=None, limit=50):
        user = authenticated_user(info)
        queryset = branch_queryset_for(user)
        if active is not None:
            queryset = queryset.filter(is_active=active)
        return queryset.select_related("coordinator")[:bounded_limit(limit)]

    def resolve_branch(root, info, id):
        user = authenticated_user(info)
        return branch_queryset_for(user).select_related("coordinator").filter(pk=id).first()

    def resolve_departments(root, info, branch_id=None, active=None, limit=50):
        user = authenticated_user(info)
        queryset = department_queryset_for(user).select_related("branch", "leader")
        if branch_id is not None:
            queryset = queryset.filter(branch_id=branch_id)
        if active is not None:
            queryset = queryset.filter(is_active=active)
        return queryset[:bounded_limit(limit)]

    def resolve_youths(root, info, branch_id=None, department_id=None, status=None, limit=50):
        user = authenticated_user(info)
        queryset = youth_queryset_for(user).select_related("user", "branch", "department")
        if branch_id is not None:
            queryset = queryset.filter(branch_id=branch_id)
        if department_id is not None:
            queryset = queryset.filter(department_id=department_id)
        if status:
            queryset = queryset.filter(status=status.upper())
        return queryset[:bounded_limit(limit)]

    def resolve_events(root, info, branch_id=None, status=None, limit=50):
        user = authenticated_user(info)
        queryset = event_queryset_for(user).select_related("branch")
        if branch_id is not None:
            queryset = queryset.filter(branch_id=branch_id)
        if status:
            queryset = queryset.filter(status=status.upper())
        return queryset[:bounded_limit(limit)]

    def resolve_attendance_records(root, info, event_id=None, limit=50):
        user = authenticated_user(info)
        queryset = attendance_queryset_for(user).select_related("event", "user")
        if event_id is not None:
            queryset = queryset.filter(event_id=event_id)
        return queryset[:bounded_limit(limit)]

    def resolve_analytics_summary(root, info):
        user = authenticated_user(info)
        if effective_role(user) != "SUPER_ADMIN":
            raise GraphQLError("Regional analytics are restricted to Super Administrators.")
        return {
            "total_youths": Youth.objects.exclude(status=Youth.Status.ARCHIVED).count(),
            "total_branches": Branch.objects.filter(is_active=True).count(),
            "total_departments": Department.objects.filter(is_active=True).count(),
            "active_events": Event.objects.filter(status__in=(Event.Status.SCHEDULED, Event.Status.RESCHEDULED, Event.Status.IN_PROGRESS)).count(),
        }


schema = graphene.Schema(query=Query)
