from django.contrib import admin

from .models import Branch


@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "coordinator", "is_active", "youth_count", "department_count", "event_count", "created_at")
    search_fields = ("name", "code", "address", "coordinator__username", "coordinator__email")
    list_filter = ("is_active", "created_at")
    date_hierarchy = "created_at"
    ordering = ("name",)
    list_select_related = ("coordinator",)
    autocomplete_fields = ("coordinator",)
    readonly_fields = ("created_at",)
    list_per_page = 30

    fieldsets = (
        ("Branch identity", {"fields": ("name", "code", "address")}),
        ("Leadership and availability", {"fields": ("coordinator", "is_active")}),
        ("Record information", {"fields": ("created_at",)}),
    )

    def get_queryset(self, request):
        from django.db.models import Count

        return super().get_queryset(request).annotate(
            _youth_count=Count("youths", distinct=True),
            _department_count=Count("departments", distinct=True),
            _event_count=Count("events", distinct=True),
        )

    @admin.display(description="Youths", ordering="_youth_count")
    def youth_count(self, obj):
        return obj._youth_count

    @admin.display(description="Departments", ordering="_department_count")
    def department_count(self, obj):
        return obj._department_count

    @admin.display(description="Events", ordering="_event_count")
    def event_count(self, obj):
        return obj._event_count
