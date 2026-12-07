from django.contrib import admin

from .models import AIProviderConfig, CollectionRun, SearchProfile, SearchProviderConfig


@admin.register(AIProviderConfig)
class AIProviderAdmin(admin.ModelAdmin):
    """API keys are encrypted and never shown; manage them in the web app (Settings → AI providers)."""
    list_display = ("name", "provider", "model", "enabled", "use_for_extraction", "last_validated_at")
    exclude = ("api_key_encrypted",)


@admin.register(SearchProviderConfig)
class SearchProviderAdmin(admin.ModelAdmin):
    list_display = ("name", "adapter", "enabled", "max_rpm", "last_validated_at")
    exclude = ("credentials_encrypted",)


@admin.register(SearchProfile)
class SearchProfileAdmin(admin.ModelAdmin):
    list_display = ("name", "provider", "result_limit", "schedule_cron", "enabled", "last_run_at")


@admin.register(CollectionRun)
class CollectionRunAdmin(admin.ModelAdmin):
    list_display = ("id", "profile", "status", "fetched", "new_jobs", "duplicates", "started_at")
