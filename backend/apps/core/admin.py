from django.contrib import admin

from .models import AppSettings, AuditLog, BackgroundTask, WorkerHeartbeat


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("ts", "actor", "action", "object_type", "object_id", "ip")
    list_filter = ("action",)
    search_fields = ("action", "object_type", "object_id", "actor__username")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(BackgroundTask)
class TaskAdmin(admin.ModelAdmin):
    list_display = ("id", "kind", "status", "progress", "attempts", "created_at", "finished_at")
    list_filter = ("status", "kind")


@admin.register(AppSettings)
class AppSettingsAdmin(admin.ModelAdmin):
    """Online mode must be enabled through the web app (it runs the provider validation); read-only here."""
    readonly_fields = ("online_mode", "external_ai_enabled", "search_api_enabled", "scraping_enabled",
                       "online_validated_at", "online_validation_report")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register(WorkerHeartbeat)
