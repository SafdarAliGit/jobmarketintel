from django.contrib import admin

from .models import (Category, Company, CurrencyRate, Job, JobQualification, JobSkill, Location, ProcessingRun,
                     Qualification, Salary, Skill, SkillAlias, SkillAnnotation, SkillCandidate, Source)


class JobSkillInline(admin.TabularInline):
    model = JobSkill
    extra = 0
    autocomplete_fields = ("skill",)
    readonly_fields = ("processing_run",)


@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = ("title", "company", "location", "category", "seniority", "posted_at", "nlp_status", "source")
    list_filter = ("category", "nlp_status", "seniority", "source", "employment_type")
    search_fields = ("title", "company__name", "description")
    date_hierarchy = "posted_at"
    raw_id_fields = ("company", "location", "duplicate_of", "import_batch", "collection_run")
    readonly_fields = ("dedupe_hash", "raw_record", "collected_at")
    inlines = [JobSkillInline]


class AliasInline(admin.TabularInline):
    model = SkillAlias
    extra = 1
    exclude = ("alias_key",)


@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "category", "active")
    list_filter = ("kind", "category", "active")
    search_fields = ("name", "aliases__alias")
    inlines = [AliasInline]


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "is_target", "active")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    search_fields = ("name",)


@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    list_display = ("city", "region", "country_code", "remote_type")
    list_filter = ("country_code", "remote_type")
    search_fields = ("city", "country")


@admin.register(SkillCandidate)
class CandidateAdmin(admin.ModelAdmin):
    list_display = ("term", "occurrences", "status", "suggested_skill")
    list_filter = ("status",)


for m in (Source, Qualification, JobQualification, Salary, CurrencyRate, ProcessingRun, SkillAnnotation):
    admin.site.register(m)
