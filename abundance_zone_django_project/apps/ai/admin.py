from django.contrib import admin

from .models import AIConversation, AIInsightSnapshot, AIMessage, DailyBibleVerse


@admin.register(AIConversation)
class AIConversationAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "created_at", "updated_at")
    search_fields = ("title", "user__username")


@admin.register(AIMessage)
class AIMessageAdmin(admin.ModelAdmin):
    list_display = ("conversation", "role", "created_at")
    list_filter = ("role",)


@admin.register(AIInsightSnapshot)
class AIInsightSnapshotAdmin(admin.ModelAdmin):
    list_display = ("scope", "generated_by", "created_at")


@admin.register(DailyBibleVerse)
class DailyBibleVerseAdmin(admin.ModelAdmin):
    list_display = ("day", "reference", "provider", "created_at")
    search_fields = ("reference", "verse_text")
    readonly_fields = ("created_at",)
