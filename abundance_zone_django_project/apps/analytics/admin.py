from django.contrib import admin

from .models import MetricSnapshot


@admin.register(MetricSnapshot)
class MetricSnapshotAdmin(admin.ModelAdmin):
    list_display = ("name", "value", "captured_at", "dimension_summary")
    list_filter = ("captured_at", "name")
    search_fields = ("name",)
    date_hierarchy = "captured_at"
    ordering = ("-captured_at", "name")
    readonly_fields = ("captured_at",)
    list_per_page = 30

    fieldsets = (
        ("Analytics metric", {"fields": ("name", "value", "captured_at")}),
        ("Event and report attributes", {"fields": ("dimensions",)}),
    )

    @admin.display(description="Dimensions")
    def dimension_summary(self, obj):
        if not obj.dimensions:
            return "No dimensions"
        return ", ".join(f"{key}: {value}" for key, value in list(obj.dimensions.items())[:4])
