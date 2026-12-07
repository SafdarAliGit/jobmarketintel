from django.contrib import admin

from .models import ImportBatch, ImportMapping, ImportRowError


@admin.register(ImportBatch)
class ImportBatchAdmin(admin.ModelAdmin):
    list_display = ("id", "original_filename", "status", "rows_total", "rows_imported", "rows_duplicate", "rows_error", "created_at")
    list_filter = ("status",)


@admin.register(ImportRowError)
class RowErrorAdmin(admin.ModelAdmin):
    list_display = ("batch", "row_number", "field", "code", "message")
    list_filter = ("code",)


admin.site.register(ImportMapping)
