from django.contrib import admin

from .models import Payment, Pledge, Transaction


@admin.register(Pledge)
class PledgeAdmin(admin.ModelAdmin):
    list_display = ("pledge_owner", "branch", "pledge_type", "amount", "amount_paid", "status", "due_date", "created_at")
    list_filter = ("status", "pledge_type", "branch", "due_date", "created_at")
    search_fields = ("user__username", "user__email", "user__first_name", "user__last_name", "project", "description", "branch__name")
    date_hierarchy = "created_at"
    ordering = ("-created_at",)
    list_select_related = ("user", "branch")
    autocomplete_fields = ("user", "branch")
    readonly_fields = ("created_at",)
    list_per_page = 30

    fieldsets = (
        ("Pledge details", {"fields": ("user", "branch", "pledge_type", "project", "description")}),
        ("Financial values", {"fields": ("amount", "amount_paid", "status", "due_date")}),
        ("Record information", {"fields": ("created_at",)}),
    )

    @admin.display(description="Pledge holder", ordering="user__first_name")
    def pledge_owner(self, obj):
        return obj.user.get_full_name() or obj.user.username


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("pledge", "amount", "paid_at", "verified_at", "notes")
    list_filter = ("paid_at", "verified_at", "pledge__branch", "pledge__pledge_type")
    search_fields = ("pledge__user__username", "pledge__user__email", "notes", "pledge__project")
    date_hierarchy = "paid_at"
    autocomplete_fields = ("pledge",)
    list_select_related = ("pledge", "pledge__user", "pledge__branch")
    list_per_page = 30


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ("branch", "transaction_type", "amount", "description", "recorded_by", "transaction_date", "created_at")
    list_filter = ("transaction_type", "branch", "transaction_date", "recorded_by")
    search_fields = ("description", "branch__name", "recorded_by__username", "recorded_by__email")
    date_hierarchy = "transaction_date"
    autocomplete_fields = ("branch", "recorded_by")
    readonly_fields = ("created_at",)
    list_select_related = ("branch", "recorded_by")
    list_per_page = 30
