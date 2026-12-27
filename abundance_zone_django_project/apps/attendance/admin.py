from django.contrib import admin

from .models import Attendance


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
	list_display = (
		"event",
		"username",
		"email",
		"role",
		"is_verified",
		"is_active",
		"branch",
		"status",
		"checked_in_at",
		"checked_out_at",
		"method",
		"recorded_by",
	)
	list_filter = (
		"status",
		"method",
		"event__event_type",
		"event__branch",
		"user__role",
		"user__is_verified",
		"user__is_active",
		"event__starts_at",
	)
	search_fields = (
		"event__title",
		"user__username",
		"user__first_name",
		"user__last_name",
		"user__email",
		"recorded_by__username",
	)
	date_hierarchy = "event__starts_at"
	ordering = ("-event__starts_at", "user__username")
	list_select_related = ("event", "event__branch", "user", "user__branch", "recorded_by")
	autocomplete_fields = ("event", "user", "recorded_by")
	readonly_fields = ("recorded_by",)
	exclude = ("qr_token",)
	list_per_page = 50

	@admin.display(description="Username", ordering="user__username")
	def username(self, obj):
		return obj.user.username

	@admin.display(description="Email address", ordering="user__email")
	def email(self, obj):
		return obj.user.email

	@admin.display(description="Role", ordering="user__role")
	def role(self, obj):
		return obj.user.get_role_display()

	@admin.display(boolean=True, description="Is verified", ordering="user__is_verified")
	def is_verified(self, obj):
		return obj.user.is_verified

	@admin.display(boolean=True, description="Active", ordering="user__is_active")
	def is_active(self, obj):
		return obj.user.is_active

	@admin.display(description="Branch", ordering="event__branch__name")
	def branch(self, obj):
		return obj.event.branch.name if obj.event.branch_id else "Regional"

	def save_model(self, request, obj, form, change):
		if not change:
			obj.recorded_by = request.user
		super().save_model(request, obj, form, change)
