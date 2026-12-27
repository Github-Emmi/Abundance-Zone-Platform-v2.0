from django.contrib import admin

from .models import Youth


@admin.action(description="Archive selected youth and retain history")
def archive_youth(modeladmin, request, queryset):
	queryset.exclude(status=Youth.Status.ARCHIVED).update(status=Youth.Status.ARCHIVED)


@admin.register(Youth)
class YouthAdmin(admin.ModelAdmin):
	list_display = ("display_name", "branch", "department", "status", "engagement_score", "risk_score", "joined_at")
	list_filter = ("status", "gender", "branch", "department", "is_worker")
	search_fields = ("user__first_name", "user__last_name", "user__username", "user__email", "user__phone")
	autocomplete_fields = ("user", "branch", "department")
	list_select_related = ("user", "branch", "department")
	actions = (archive_youth,)

	@admin.display(description="Youth", ordering="user__first_name")
	def display_name(self, obj):
		return obj.user.get_full_name() or obj.user.username
