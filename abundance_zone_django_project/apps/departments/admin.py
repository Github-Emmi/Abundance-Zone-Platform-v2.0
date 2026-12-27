from django.contrib import admin

from apps.accounts.decorators import effective_role

from .models import Department


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
	list_display = ("name", "branch", "leader", "is_active")
	search_fields = ("name", "branch__name", "branch__code")
	list_filter = ("is_active", "branch")

	def has_module_permission(self, request):
		return effective_role(request.user) == "SUPER_ADMIN" or super().has_module_permission(request)

	def has_view_permission(self, request, obj=None):
		return effective_role(request.user) == "SUPER_ADMIN" or super().has_view_permission(request, obj)

	def has_add_permission(self, request):
		return effective_role(request.user) == "SUPER_ADMIN" or super().has_add_permission(request)

	def has_change_permission(self, request, obj=None):
		return effective_role(request.user) == "SUPER_ADMIN" or super().has_change_permission(request, obj)

	def has_delete_permission(self, request, obj=None):
		return effective_role(request.user) == "SUPER_ADMIN" or super().has_delete_permission(request, obj)
