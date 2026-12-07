from django.conf import settings
from django.db import models


class AppSettings(models.Model):
    """Singleton (pk=1). Offline-first defaults."""

    class Meta:
        verbose_name = verbose_name_plural = "application settings"

    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    online_mode = models.BooleanField(default=False)
    external_ai_enabled = models.BooleanField(default=False)
    search_api_enabled = models.BooleanField(default=False)
    scraping_enabled = models.BooleanField(default=False)
    local_nlp_enabled = models.BooleanField(default=True)
    file_import_enabled = models.BooleanField(default=True)
    base_currency = models.CharField(max_length=3, default="USD")
    emerging_thresholds = models.JSONField(default=dict, blank=True)
    online_validated_at = models.DateTimeField(null=True, blank=True)
    online_validation_report = models.JSONField(default=list, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    DEFAULT_EMERGING = {"window_months": 6, "min_support": 20, "min_delta_pp": 2.0, "min_relative_growth": 0.5}

    @classmethod
    def get(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    @property
    def thresholds(self):
        return {**self.DEFAULT_EMERGING, **(self.emerging_thresholds or {})}

    def network_features(self):
        on = self.online_mode
        return {"external_ai": on and self.external_ai_enabled, "search_api": on and self.search_api_enabled,
                "scraping": on and self.scraping_enabled, "updates": False}


class AuditLog(models.Model):
    ts = models.DateTimeField(auto_now_add=True, db_index=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=80, db_index=True)
    object_type = models.CharField(max_length=80, blank=True)
    object_id = models.CharField(max_length=64, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    changes = models.JSONField(default=dict, blank=True)

    class Meta:
        indexes = [models.Index(fields=["actor", "ts"])]
        ordering = ["-ts"]


class BackgroundTask(models.Model):
    STATUS = [(s, s) for s in ("queued", "running", "done", "failed", "cancelled")]
    kind = models.CharField(max_length=80)
    payload = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=12, choices=STATUS, default="queued")
    priority = models.SmallIntegerField(default=5)  # lower = sooner
    attempts = models.PositiveSmallIntegerField(default=0)
    max_attempts = models.PositiveSmallIntegerField(default=3)
    run_after = models.DateTimeField(null=True, blank=True)
    locked_by = models.CharField(max_length=80, blank=True)
    lease_until = models.DateTimeField(null=True, blank=True)
    progress = models.PositiveSmallIntegerField(default=0)
    message = models.CharField(max_length=300, blank=True)
    result = models.JSONField(default=dict, blank=True)
    error = models.TextField(blank=True)
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["status", "run_after", "priority"])]
        ordering = ["-id"]


class WorkerHeartbeat(models.Model):
    name = models.CharField(max_length=80, unique=True)
    pid = models.IntegerField()
    beat_at = models.DateTimeField()
    current_task = models.ForeignKey(BackgroundTask, null=True, blank=True, on_delete=models.SET_NULL)
