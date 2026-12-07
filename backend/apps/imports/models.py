from django.conf import settings
from django.db import models


class ImportMapping(models.Model):
    FILE_KIND = [(k, k) for k in ("csv", "json", "xlsx", "any")]
    name = models.CharField(max_length=120, unique=True)
    file_kind = models.CharField(max_length=5, choices=FILE_KIND, default="any")
    column_map = models.JSONField(default=dict)
    required_fields = models.JSONField(default=list)
    options = models.JSONField(default=dict, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class ImportBatch(models.Model):
    STATUS = [(s, s) for s in ("uploaded", "validating", "importing", "processing", "done", "failed", "cancelled")]
    original_filename = models.CharField(max_length=255)
    file_kind = models.CharField(max_length=5)
    file_size = models.BigIntegerField(default=0)
    file_sha256 = models.CharField(max_length=64, db_index=True)
    stored_path = models.CharField(max_length=500)
    mapping = models.ForeignKey(ImportMapping, null=True, blank=True, on_delete=models.SET_NULL)
    mapping_snapshot = models.JSONField(default=dict, blank=True)
    source = models.ForeignKey("jobs.Source", null=True, blank=True, on_delete=models.SET_NULL)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    status = models.CharField(max_length=12, choices=STATUS, default="uploaded")
    rows_total = models.PositiveIntegerField(default=0)
    rows_imported = models.PositiveIntegerField(default=0)
    rows_duplicate = models.PositiveIntegerField(default=0)
    rows_error = models.PositiveIntegerField(default=0)
    error_message = models.TextField(blank=True)
    task = models.ForeignKey("core.BackgroundTask", null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-id"]
        verbose_name_plural = "import batches"


class ImportRowError(models.Model):
    batch = models.ForeignKey(ImportBatch, on_delete=models.CASCADE, related_name="row_errors")
    row_number = models.PositiveIntegerField()
    field = models.CharField(max_length=80, blank=True)
    code = models.CharField(max_length=20)
    message = models.CharField(max_length=500)
    raw_row = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["row_number"]
