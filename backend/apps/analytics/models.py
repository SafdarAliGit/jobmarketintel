from django.conf import settings
from django.db import models


class SkillTrendSnapshot(models.Model):
    skill = models.ForeignKey("jobs.Skill", on_delete=models.CASCADE, related_name="snapshots")
    category = models.ForeignKey("jobs.Category", null=True, blank=True, on_delete=models.CASCADE)
    granularity = models.CharField(max_length=8, default="month")
    period_start = models.DateField()
    country_code = models.CharField(max_length=2, blank=True, default="")
    job_count = models.PositiveIntegerField()
    total_jobs = models.PositiveIntegerField()
    share = models.FloatField()
    computed_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(
            fields=["skill", "category", "granularity", "period_start", "country_code"], name="uniq_snapshot",
            nulls_distinct=False)]
        indexes = [models.Index(fields=["granularity", "period_start"])]


class Report(models.Model):
    KIND = [("pdf", "pdf"), ("csv", "csv")]
    kind = models.CharField(max_length=3, choices=KIND)
    report_type = models.CharField(max_length=30)
    params = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=10, default="queued")
    file_path = models.CharField(max_length=500, blank=True)
    file_sha256 = models.CharField(max_length=64, blank=True)
    error = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
