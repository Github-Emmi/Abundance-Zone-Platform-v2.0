from django.db import transaction
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.decorators import effective_role
from apps.analytics.services import dashboard_metrics
from apps.attendance.models import Attendance
from apps.events.models import RSVP, Event
from apps.finance.models import Payment
from apps.notifications.models import Notification
from apps.youths.models import Youth

from .permissions import RolePermission
from .scopes import (
    attendance_queryset_for,
    branch_queryset_for,
    department_queryset_for,
    event_queryset_for,
    payment_queryset_for,
    pledge_queryset_for,
    transaction_queryset_for,
    youth_queryset_for,
)
from .serializers import (
    AttendanceSerializer,
    BranchSerializer,
    CurrentUserSerializer,
    DepartmentSerializer,
    EventSerializer,
    NotificationSerializer,
    PaymentSerializer,
    PledgeSerializer,
    RSVPSerializer,
    TransactionSerializer,
    YouthSerializer,
)

SUPER_ADMIN = "SUPER_ADMIN"
BRANCH_COORDINATOR = "BRANCH_COORDINATOR"
DEPARTMENT_LEADER = "DEPARTMENT_LEADER"
YOUTH_MEMBER = "YOUTH_MEMBER"
ADMIN_ROLES = (SUPER_ADMIN, BRANCH_COORDINATOR)
ALL_ROLES = (SUPER_ADMIN, BRANCH_COORDINATOR, DEPARTMENT_LEADER, YOUTH_MEMBER)


class ScopedModelViewSet(viewsets.ModelViewSet):
    permission_classes = (RolePermission,)
    read_roles = ALL_ROLES
    write_roles = ADMIN_ROLES


class BranchViewSet(ScopedModelViewSet):
    serializer_class = BranchSerializer
    read_roles = ALL_ROLES
    write_roles = (SUPER_ADMIN,)

    def get_queryset(self):
        return branch_queryset_for(self.request.user).select_related("coordinator")

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=("is_active",))

    @action(detail=True, methods=("get",))
    def stats(self, request, pk=None):
        branch = self.get_object()
        return Response({
            "branch_id": branch.pk,
            "name": branch.name,
            "youth_count": branch.youths.exclude(status=Youth.Status.ARCHIVED).count(),
            "active_departments": branch.departments.filter(is_active=True).count(),
            "active_events": branch.events.filter(status__in=(Event.Status.SCHEDULED, Event.Status.RESCHEDULED, Event.Status.IN_PROGRESS)).count(),
            "revenue": Payment.objects.filter(pledge__branch=branch).aggregate(total=Sum("amount"))["total"] or 0,
        })

    @action(detail=True, methods=("get",))
    def departments(self, request, pk=None):
        branch = self.get_object()
        queryset = department_queryset_for(request.user).filter(branch=branch).select_related("branch", "leader").order_by("name", "pk")
        page = self.paginate_queryset(queryset)
        serializer = DepartmentSerializer(page or queryset, many=True, context={"request": request})
        return self.get_paginated_response(serializer.data) if page is not None else Response(serializer.data)

    @action(detail=True, methods=("get",))
    def youths(self, request, pk=None):
        branch = self.get_object()
        queryset = youth_queryset_for(request.user).filter(branch=branch).select_related("user", "branch", "department").order_by("pk")
        page = self.paginate_queryset(queryset)
        serializer = YouthSerializer(page or queryset, many=True, context={"request": request})
        return self.get_paginated_response(serializer.data) if page is not None else Response(serializer.data)


class DepartmentViewSet(ScopedModelViewSet):
    serializer_class = DepartmentSerializer
    read_roles = ALL_ROLES
    write_roles = ADMIN_ROLES

    def get_queryset(self):
        return (
            department_queryset_for(self.request.user)
            .select_related("branch", "leader")
            .annotate(_member_count=Count("youths"))
            .order_by("branch__name", "name", "pk")
        )

    def perform_create(self, serializer):
        branch = serializer.validated_data["branch"]
        self._check_branch_write_access(branch)
        serializer.save()

    def perform_update(self, serializer):
        self._check_branch_write_access(serializer.validated_data.get("branch", serializer.instance.branch))
        serializer.save()

    def _check_branch_write_access(self, branch):
        if effective_role(self.request.user) == BRANCH_COORDINATOR and branch.coordinator_id != self.request.user.pk:
            raise PermissionDenied("You can only manage departments in a branch you coordinate.")

    def perform_destroy(self, instance):
        self._check_branch_write_access(instance.branch)
        instance.is_active = False
        instance.save(update_fields=("is_active",))

    @action(detail=True, methods=("get",))
    def members(self, request, pk=None):
        department = self.get_object()
        members = Youth.objects.filter(department=department).select_related("user", "branch", "department")
        page = self.paginate_queryset(members)
        serializer = YouthSerializer(page or members, many=True, context=self.get_serializer_context())
        return self.get_paginated_response(serializer.data) if page is not None else Response(serializer.data)

    @action(detail=True, methods=("get",))
    def analytics(self, request, pk=None):
        department = self.get_object()
        records = Attendance.objects.filter(event__departments=department).exclude(status=Attendance.Status.EXCUSED)
        total = records.count()
        present = records.filter(status__in=(Attendance.Status.PRESENT, Attendance.Status.CHECKED_IN, Attendance.Status.EARLY_DEPARTURE, Attendance.Status.LATE)).count()
        return Response({
            "department_id": department.pk,
            "member_count": department.youths.exclude(status=Youth.Status.ARCHIVED).count(),
            "event_count": department.events.count(),
            "attendance_records": total,
            "attendance_rate": round(present / total * 100, 2) if total else 0,
        })

    @action(detail=True, methods=("get",))
    def attendance(self, request, pk=None):
        department = self.get_object()
        queryset = attendance_queryset_for(request.user).filter(event__departments=department).select_related("event", "user", "recorded_by")
        page = self.paginate_queryset(queryset)
        serializer = AttendanceSerializer(page or queryset, many=True, context=self.get_serializer_context())
        return self.get_paginated_response(serializer.data) if page is not None else Response(serializer.data)


class YouthViewSet(ScopedModelViewSet):
    serializer_class = YouthSerializer
    read_roles = ALL_ROLES
    write_roles = ADMIN_ROLES

    def get_queryset(self):
        queryset = youth_queryset_for(self.request.user).select_related("user", "branch", "department").order_by("pk")
        status_filter = self.request.query_params.get("status")
        branch_id = self.request.query_params.get("branch")
        department_id = self.request.query_params.get("department")
        search = self.request.query_params.get("search")
        if status_filter:
            queryset = queryset.filter(status=status_filter.upper())
        if branch_id:
            queryset = queryset.filter(branch_id=branch_id)
        if department_id:
            queryset = queryset.filter(department_id=department_id)
        if search:
            queryset = queryset.filter(Q(user__first_name__icontains=search) | Q(user__last_name__icontains=search) | Q(user__username__icontains=search))
        return queryset

    def perform_destroy(self, instance):
        instance.status = Youth.Status.ARCHIVED
        instance.save(update_fields=("status",))

    @action(detail=True, methods=("post",))
    def archive(self, request, pk=None):
        youth = self.get_object()
        youth.status = Youth.Status.ARCHIVED
        youth.save(update_fields=("status",))
        return Response(YouthSerializer(youth, context=self.get_serializer_context()).data)

    @action(detail=True, methods=("get",))
    def attendance(self, request, pk=None):
        youth = self.get_object()
        queryset = attendance_queryset_for(request.user).filter(user=youth.user).select_related("event", "user", "recorded_by")
        page = self.paginate_queryset(queryset)
        serializer = AttendanceSerializer(page or queryset, many=True, context=self.get_serializer_context())
        return self.get_paginated_response(serializer.data) if page is not None else Response(serializer.data)

    @action(detail=True, methods=("get",))
    def analytics(self, request, pk=None):
        from apps.ai.services import AttendanceRiskPredictor

        youth = self.get_object()
        return Response(AttendanceRiskPredictor().analyze_youth(youth))


class EventViewSet(ScopedModelViewSet):
    serializer_class = EventSerializer
    read_roles = ALL_ROLES
    write_roles = (SUPER_ADMIN, BRANCH_COORDINATOR)

    def get_queryset(self):
        queryset = event_queryset_for(self.request.user).select_related("branch", "created_by").prefetch_related("departments")
        if effective_role(self.request.user) == BRANCH_COORDINATOR and self.request.method not in ("GET", "HEAD", "OPTIONS"):
            queryset = queryset.filter(branch__in=branch_queryset_for(self.request.user), is_regional=False)
        status_filter = self.request.query_params.get("status")
        branch_id = self.request.query_params.get("branch")
        if status_filter:
            queryset = queryset.filter(status=status_filter.upper())
        if branch_id:
            queryset = queryset.filter(branch_id=branch_id)
        return queryset

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def perform_destroy(self, instance):
        instance.status = Event.Status.CANCELLED
        instance.save(update_fields=("status", "updated_at"))

    @action(detail=True, methods=("post",), permission_classes=(IsAuthenticated,))
    def rsvp(self, request, pk=None):
        event = self.get_object()
        role = effective_role(request.user)
        if role not in (YOUTH_MEMBER, SUPER_ADMIN):
            raise PermissionDenied("Only Youth Members and Super Admins may RSVP.")
        if role == YOUTH_MEMBER:
            profile = getattr(request.user, "youth_profile", None)
            if not profile:
                raise PermissionDenied("Your Youth profile is required to RSVP.")
            if not event.is_regional and profile.branch_id != event.branch_id:
                raise PermissionDenied("You can only RSVP to events for your branch.")
            if event.target_roles and role not in event.target_roles:
                raise PermissionDenied("This event is not targeted to your role.")
        rsvp_status = str(request.data.get("status", "")).upper()
        if rsvp_status not in RSVP.Status.values:
            raise ValidationError({"status": "Choose a valid RSVP status."})
        if event.status not in (Event.Status.SCHEDULED, Event.Status.RESCHEDULED):
            raise ValidationError("This event is not accepting RSVPs.")
        with transaction.atomic():
            locked_event = Event.objects.select_for_update().get(pk=event.pk)
            if rsvp_status == RSVP.Status.ATTENDING and locked_event.capacity:
                going = locked_event.rsvps.filter(status=RSVP.Status.ATTENDING)
                already_going = going.filter(user=request.user).exists()
                if going.count() >= locked_event.capacity and not already_going:
                    return Response({"detail": "This event has reached its RSVP capacity."}, status=status.HTTP_409_CONFLICT)
            rsvp, _ = RSVP.objects.update_or_create(
                event=locked_event,
                user=request.user,
                defaults={"status": rsvp_status},
            )
        return Response(RSVPSerializer(rsvp).data)

    @action(detail=True, methods=("get",), permission_classes=(RolePermission,), read_roles=ADMIN_ROLES)
    def rsvps(self, request, pk=None):
        event = self.get_object()
        rsvps = event.rsvps.select_related("user").all()
        page = self.paginate_queryset(rsvps)
        serializer = RSVPSerializer(page or rsvps, many=True)
        return self.get_paginated_response(serializer.data) if page is not None else Response(serializer.data)


class AttendanceViewSet(ScopedModelViewSet):
    serializer_class = AttendanceSerializer
    read_roles = ALL_ROLES
    write_roles = (SUPER_ADMIN, BRANCH_COORDINATOR, DEPARTMENT_LEADER)

    def get_queryset(self):
        return attendance_queryset_for(self.request.user).select_related("event", "user", "recorded_by")

    def perform_create(self, serializer):
        serializer.save(recorded_by=self.request.user)

    @action(detail=False, methods=("get",))
    def summary(self, request):
        queryset = attendance_queryset_for(request.user)
        counts = {row["status"]: row["count"] for row in queryset.values("status").annotate(count=Count("pk"))}
        total = sum(counts.values())
        present = sum(counts.get(value, 0) for value in (
            Attendance.Status.PRESENT,
            Attendance.Status.CHECKED_IN,
            Attendance.Status.EARLY_DEPARTURE,
            Attendance.Status.LATE,
        ))
        return Response({"total": total, "by_status": counts, "attendance_rate": round(present / total * 100, 2) if total else 0})

    @action(detail=False, methods=("get",))
    def heatmap(self, request):
        queryset = attendance_queryset_for(request.user).exclude(checked_in_at__isnull=True)
        rows = queryset.values("checked_in_at__date", "status").annotate(count=Count("pk")).order_by("checked_in_at__date", "status")
        return Response([{"date": row["checked_in_at__date"], "status": row["status"], "count": row["count"]} for row in rows])

    @action(detail=False, methods=("post",), url_path="bulk")
    def bulk(self, request):
        event = get_object_or_404(Event.objects.filter(pk=request.data.get("event_id")), pk=request.data.get("event_id"))
        if not event_queryset_for(request.user).filter(pk=event.pk).exists():
            raise PermissionDenied("This event is outside your authorized scope.")
        records = request.data.get("records")
        if not isinstance(records, list) or not records:
            raise ValidationError({"records": "Provide a non-empty list of attendance records."})
        if any(not isinstance(row, dict) for row in records):
            raise ValidationError({"records": "Each attendance record must be an object."})
        valid_youth_user_ids = set(youth_queryset_for(request.user).values_list("user_id", flat=True))
        writes = []
        for row in records:
            serializer = AttendanceSerializer(data={**row, "event": event.pk}, context=self.get_serializer_context())
            serializer.is_valid(raise_exception=True)
            attendee = serializer.validated_data["user"]
            if attendee.pk not in valid_youth_user_ids:
                raise PermissionDenied("An attendee is outside your authorized branch or department.")
            writes.append((attendee, serializer.validated_data["status"]))
        with transaction.atomic():
            for attendee, record_status in writes:
                Attendance.objects.update_or_create(
                    event=event,
                    user=attendee,
                    defaults={"status": record_status, "recorded_by": request.user},
                )
        return Response({"event_id": event.pk, "recorded": len(writes)}, status=status.HTTP_200_OK)


class PledgeViewSet(ScopedModelViewSet):
    serializer_class = PledgeSerializer
    read_roles = ALL_ROLES
    write_roles = ADMIN_ROLES

    def get_queryset(self):
        return pledge_queryset_for(self.request.user).select_related("user", "branch")


class PaymentViewSet(ScopedModelViewSet):
    serializer_class = PaymentSerializer
    read_roles = ALL_ROLES
    write_roles = ADMIN_ROLES

    def get_queryset(self):
        return payment_queryset_for(self.request.user).select_related("pledge", "pledge__user", "pledge__branch")


class TransactionViewSet(ScopedModelViewSet):
    serializer_class = TransactionSerializer
    read_roles = ADMIN_ROLES
    write_roles = ADMIN_ROLES

    def get_queryset(self):
        return transaction_queryset_for(self.request.user).select_related("branch", "recorded_by")

    def perform_create(self, serializer):
        serializer.save(recorded_by=self.request.user)


class NotificationViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = NotificationSerializer
    permission_classes = (RolePermission,)
    read_roles = ALL_ROLES
    write_roles = ()

    def get_queryset(self):
        return Notification.objects.filter(recipient=self.request.user).select_related("event")


class CurrentUserAPIView(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request):
        return Response(CurrentUserSerializer(request.user).data)


class AnalyticsSummaryAPIView(APIView):
    permission_classes = (RolePermission,)
    read_roles = (SUPER_ADMIN,)
    write_roles = ()

    def get(self, request):
        return Response(dashboard_metrics())