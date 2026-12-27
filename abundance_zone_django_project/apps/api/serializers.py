from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework import serializers

from apps.attendance.models import Attendance
from apps.branches.models import Branch
from apps.departments.models import Department
from apps.events.models import RSVP, Event
from apps.finance.models import Payment, Pledge, Transaction
from apps.notifications.models import Notification
from apps.youths.models import Youth

from .scopes import (
    branch_queryset_for,
    department_queryset_for,
    event_queryset_for,
    youth_queryset_for,
)

User = get_user_model()
BRANCH_COORDINATOR = "BRANCH_COORDINATOR"
DEPARTMENT_LEADER = "DEPARTMENT_LEADER"
YOUTH_MEMBER = "YOUTH_MEMBER"


class BranchSerializer(serializers.ModelSerializer):
    coordinator = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(role=BRANCH_COORDINATOR),
        allow_null=True,
        required=False,
    )

    class Meta:
        model = Branch
        fields = ("id", "name", "code", "address", "coordinator", "is_active", "created_at")
        read_only_fields = ("id", "created_at")


class DepartmentSerializer(serializers.ModelSerializer):
    leader = serializers.PrimaryKeyRelatedField(read_only=True)
    leader_name = serializers.SerializerMethodField()
    leader_youth_id = serializers.PrimaryKeyRelatedField(
        source="leader_youth_profile",
        queryset=Youth.objects.select_related("user", "branch"),
        write_only=True,
        required=False,
        allow_null=True,
    )
    member_count = serializers.SerializerMethodField()

    class Meta:
        model = Department
        fields = ("id", "branch", "name", "description", "leader", "leader_name", "leader_youth_id", "member_count", "is_active")
        read_only_fields = ("id", "leader", "leader_name", "member_count")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            self.fields["branch"].queryset = branch_queryset_for(request.user)
            self.fields["leader_youth_id"].queryset = youth_queryset_for(request.user)

    def get_leader_name(self, department):
        if not department.leader_id:
            return None
        return department.leader.get_full_name() or department.leader.username

    def get_member_count(self, department):
        return getattr(department, "_member_count", department.youths.count())

    def validate(self, attrs):
        branch = attrs.get("branch", getattr(self.instance, "branch", None))
        youth = attrs.get("leader_youth_profile")
        if youth and branch and youth.branch_id != branch.pk:
            raise serializers.ValidationError({"leader_youth_id": "The selected Youth must belong to this branch."})
        if youth:
            other_leadership = youth.user.led_departments.exclude(pk=getattr(self.instance, "pk", None))
            if other_leadership.exists():
                raise serializers.ValidationError({"leader_youth_id": "This Youth already leads another department."})
        if (
            self.instance
            and branch
            and branch.pk != self.instance.branch_id
            and self.instance.leader_id
            and "leader_youth_profile" not in attrs
        ):
            raise serializers.ValidationError({"leader_youth_id": "Choose a leader from the new branch when moving this department."})
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        youth = validated_data.pop("leader_youth_profile", None)
        department = Department.objects.create(leader=youth.user if youth else None, **validated_data)
        if youth:
            self._assign_youth_leader(youth, department)
        return department

    @transaction.atomic
    def update(self, instance, validated_data):
        leader_was_supplied = "leader_youth_profile" in validated_data
        youth = validated_data.pop("leader_youth_profile", None)
        for name, value in validated_data.items():
            setattr(instance, name, value)
        if leader_was_supplied:
            instance.leader = youth.user if youth else None
        instance.save()
        if youth:
            self._assign_youth_leader(youth, instance)
        return instance

    @staticmethod
    def _assign_youth_leader(youth, department):
        youth.user.role = DEPARTMENT_LEADER
        youth.user.department = department
        youth.user.save(update_fields=("role", "department"))
        youth.department = department
        youth.save(update_fields=("department",))


class YouthSerializer(serializers.ModelSerializer):
    user_name = serializers.SerializerMethodField()

    class Meta:
        model = Youth
        fields = (
            "id", "user", "user_name", "branch", "department", "status", "gender", "date_of_birth",
            "address", "is_worker", "joined_at", "engagement_score", "risk_score", "photo",
        )
        read_only_fields = ("id", "user_name", "joined_at", "engagement_score", "risk_score")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            self.fields["branch"].queryset = branch_queryset_for(request.user)
            self.fields["department"].queryset = department_queryset_for(request.user)
            self.fields["user"].queryset = User.objects.filter(role__in=(YOUTH_MEMBER, DEPARTMENT_LEADER))

    def get_user_name(self, youth):
        return youth.user.get_full_name() or youth.user.username

    def validate(self, attrs):
        branch = attrs.get("branch", getattr(self.instance, "branch", None))
        department = attrs.get("department", getattr(self.instance, "department", None))
        if branch and department and department.branch_id != branch.pk:
            raise serializers.ValidationError({"department": "The department must belong to the selected branch."})
        user = attrs.get("user", getattr(self.instance, "user", None))
        if user and user.branch_id and branch and user.branch_id != branch.pk:
            raise serializers.ValidationError({"user": "The user already belongs to another branch."})
        return attrs


class EventSerializer(serializers.ModelSerializer):
    created_by = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = Event
        fields = (
            "id", "title", "description", "branch", "event_type", "starts_at", "ends_at", "venue", "status",
            "capacity", "is_recurring", "is_regional", "target_roles", "departments", "is_active", "created_by",
            "created_at", "updated_at",
        )
        read_only_fields = ("id", "created_by", "created_at", "updated_at")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            self.fields["branch"].queryset = branch_queryset_for(request.user)
            self.fields["departments"].child_relation.queryset = department_queryset_for(request.user)

    def validate(self, attrs):
        branch = attrs.get("branch", getattr(self.instance, "branch", None))
        is_regional = attrs.get("is_regional", getattr(self.instance, "is_regional", False))
        starts_at = attrs.get("starts_at", getattr(self.instance, "starts_at", None))
        ends_at = attrs.get("ends_at", getattr(self.instance, "ends_at", None))
        if is_regional and branch:
            raise serializers.ValidationError({"branch": "Regional events cannot be assigned to a single branch."})
        if not is_regional and not branch:
            raise serializers.ValidationError({"branch": "Select a branch for a branch-specific event."})
        request = self.context.get("request")
        if request and request.user.role == BRANCH_COORDINATOR and is_regional:
            raise serializers.ValidationError({"is_regional": "Only Super Administrators may create regional events."})
        if starts_at and ends_at and ends_at <= starts_at:
            raise serializers.ValidationError({"ends_at": "Event end time must be after its start time."})
        departments = attrs.get("departments")
        if departments and branch and not is_regional and any(item.branch_id != branch.pk for item in departments):
            raise serializers.ValidationError({"departments": "Departments must belong to the selected branch."})
        return attrs


class RSVPSerializer(serializers.ModelSerializer):
    user_name = serializers.SerializerMethodField()

    class Meta:
        model = RSVP
        fields = ("id", "event", "user", "user_name", "status", "updated_at")
        read_only_fields = fields

    def get_user_name(self, rsvp):
        return rsvp.user.get_full_name() or rsvp.user.username


class AttendanceSerializer(serializers.ModelSerializer):
    recorded_by = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = Attendance
        fields = ("id", "event", "user", "status", "checked_in_at", "checked_out_at", "method", "recorded_by")
        read_only_fields = ("id", "method", "recorded_by")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            self.fields["event"].queryset = event_queryset_for(request.user)
            self.fields["user"].queryset = User.objects.filter(
                pk__in=youth_queryset_for(request.user).values("user_id"),
            )

    def validate(self, attrs):
        event = attrs.get("event", getattr(self.instance, "event", None))
        user = attrs.get("user", getattr(self.instance, "user", None))
        if event and user and event.branch_id and user.branch_id != event.branch_id:
            raise serializers.ValidationError({"user": "The attendee must belong to the event branch."})
        return attrs


class PledgeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Pledge
        fields = (
            "id", "user", "branch", "pledge_type", "amount", "amount_paid", "status", "project", "description", "due_date", "created_at",
        )
        read_only_fields = ("id", "amount_paid", "status", "created_at")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            self.fields["branch"].queryset = branch_queryset_for(request.user)
            self.fields["user"].queryset = User.objects.filter(pk__in=youth_queryset_for(request.user).values("user_id"))

    def validate(self, attrs):
        user = attrs.get("user")
        branch = attrs.get("branch")
        if user and branch and user.branch_id != branch.pk:
            raise serializers.ValidationError({"user": "The pledge member must belong to the selected branch."})
        return attrs


class PaymentSerializer(serializers.ModelSerializer):
    receipt_url = serializers.SerializerMethodField()

    class Meta:
        model = Payment
        fields = ("id", "pledge", "amount", "receipt", "receipt_url", "receipt_data", "notes", "paid_at", "verified_at")
        read_only_fields = ("id", "receipt_url", "receipt_data", "verified_at")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            from .scopes import pledge_queryset_for

            self.fields["pledge"].queryset = pledge_queryset_for(request.user)

    def get_receipt_url(self, payment):
        if not payment.receipt:
            return None
        try:
            return payment.receipt.url
        except ValueError:
            return None


class TransactionSerializer(serializers.ModelSerializer):
    recorded_by = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = Transaction
        fields = ("id", "branch", "transaction_type", "amount", "description", "recorded_by", "transaction_date", "created_at")
        read_only_fields = ("id", "recorded_by", "created_at")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            self.fields["branch"].queryset = branch_queryset_for(request.user)


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ("id", "event", "title", "message", "channel", "priority", "metadata", "is_read", "delivered_at", "read_at", "created_at")
        read_only_fields = tuple(field for field in fields if field not in ("is_read",))


class CurrentUserSerializer(serializers.ModelSerializer):
    branch_name = serializers.SerializerMethodField()
    department_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ("id", "username", "email", "first_name", "last_name", "role", "phone", "branch", "branch_name", "department", "department_name")
        read_only_fields = fields

    def get_branch_name(self, user):
        if user.branch_id:
            return user.branch.name
        if user.role == BRANCH_COORDINATOR:
            branch = user.coordinated_branches.order_by("name").first()
            return branch.name if branch else None
        if user.role == DEPARTMENT_LEADER:
            department = user.led_departments.select_related("branch").order_by("branch__name", "name").first()
            return department.branch.name if department else None
        return None

    def get_department_name(self, user):
        if user.department_id:
            return user.department.name
        if user.role == DEPARTMENT_LEADER:
            department = user.led_departments.order_by("name").first()
            return department.name if department else None
        return None