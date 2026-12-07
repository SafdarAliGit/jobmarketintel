from django.contrib import admin

from .models import Report, SkillTrendSnapshot


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ("id", "report_type", "kind", "status", "created_by", "created_at")


@admin.register(SkillTrendSnapshot)
class SnapshotAdmin(admin.ModelAdmin):
    list_display = ("skill", "category", "granularity", "period_start", "job_count", "total_jobs", "share")
    list_filter = ("granularity", "category")
