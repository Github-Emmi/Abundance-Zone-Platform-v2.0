from django.contrib import admin, messages
from django.db.models import Count

from .models import Event, RSVP


class RSVPInline(admin.TabularInline):
    model = RSVP
    extra = 0
    autocomplete_fields = ("user",)
    readonly_fields = ("updated_at",)


@admin.action(description="Cancel selected events (retain event history)")
def cancel_events(modeladmin, request, queryset):
    updated = queryset.exclude(status=Event.Status.CANCELLED).update(status=Event.Status.CANCELLED)
    modeladmin.message_user(request, f"{updated} event(s) cancelled; history retained.", messages.SUCCESS)


@admin.action(description="Archive selected completed or cancelled events")
def archive_events(modeladmin, request, queryset):
    eligible = queryset.filter(status__in=[Event.Status.COMPLETED, Event.Status.CANCELLED])
    updated = eligible.update(status=Event.Status.ARCHIVED)
    modeladmin.message_user(request, f"{updated} completed/cancelled event(s) archived.", messages.SUCCESS)


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = (
        "title", "event_type", "starts_at", "ends_at", "branch_label", "status",
        "capacity", "rsvp_count", "is_regional", "is_recurring",
    )
    list_filter = ("status", "event_type", "is_regional", "is_recurring", "branch", "starts_at")
    search_fields = ("title", "description", "venue", "branch__name", "branch__code", "created_by__username")
    date_hierarchy = "starts_at"
    ordering = ("-starts_at", "title")
    list_select_related = ("branch", "created_by")
    autocomplete_fields = ("branch", "created_by")
    readonly_fields = ("created_at", "updated_at")
    inlines = (RSVPInline,)
    actions = (cancel_events, archive_events)
    list_per_page = 30

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_rsvp_count=Count("rsvps", distinct=True))

    @admin.display(description="Branch", ordering="branch__name")
    def branch_label(self, obj):
        return obj.branch.name if obj.branch_id else "Regional"

    @admin.display(description="RSVPs")
    def rsvp_count(self, obj):
        return obj._rsvp_count


@admin.register(RSVP)
class RSVPAdmin(admin.ModelAdmin):
    list_display = ("event", "user", "status", "updated_at")
    list_filter = ("status", "event__event_type", "event__branch")
    search_fields = ("event__title", "user__first_name", "user__last_name", "user__username", "user__email")
    list_select_related = ("event", "user", "event__branch")
    autocomplete_fields = ("event", "user")
    readonly_fields = ("updated_at",)
    list_per_page = 50
