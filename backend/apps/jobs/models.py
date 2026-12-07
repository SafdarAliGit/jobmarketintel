from django.conf import settings
from django.db import models
from django.db.models import Q


class TimeStamped(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Source(TimeStamped):
    KIND = [(k, k) for k in ("file_import", "search_api", "scraper", "manual")]
    name = models.CharField(max_length=150, unique=True)
    kind = models.CharField(max_length=20, choices=KIND, default="file_import")
    base_url = models.URLField(blank=True)
    terms_notes = models.TextField(blank=True)
    enabled = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class Company(TimeStamped):
    class Meta:
        verbose_name_plural = "companies"

    name = models.CharField(max_length=255)
    normalized_name = models.CharField(max_length=255, unique=True)

    def __str__(self):
        return self.name


class Location(TimeStamped):
    REMOTE = [(k, k) for k in ("onsite", "hybrid", "remote", "unknown")]
    country_code = models.CharField(max_length=2, blank=True, db_index=True)
    country = models.CharField(max_length=100, blank=True)
    region = models.CharField(max_length=100, blank=True)
    city = models.CharField(max_length=120, blank=True, db_index=True)
    remote_type = models.CharField(max_length=10, choices=REMOTE, default="unknown")
    lat = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    lon = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    normalized_key = models.CharField(max_length=400, unique=True)

    def label(self):
        parts = [p for p in (self.city, self.region, self.country or self.country_code) if p]
        txt = ", ".join(parts) or "Unknown"
        return f"{txt} ({self.remote_type})" if self.remote_type in ("remote", "hybrid") else txt


class Category(TimeStamped):
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=120, unique=True)
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="children")
    is_target = models.BooleanField(default=False)
    keywords = models.JSONField(default=list, blank=True)
    title_keywords = models.JSONField(default=list, blank=True)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name


class Skill(TimeStamped):
    KIND = [(k, k) for k in ("language", "framework", "library", "platform", "tool", "database",
                             "concept", "soft", "methodology")]
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True)
    kind = models.CharField(max_length=20, choices=KIND, default="tool")
    category = models.ForeignKey(Category, null=True, blank=True, on_delete=models.SET_NULL, related_name="skills")
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class SkillAlias(TimeStamped):
    class Meta:
        verbose_name_plural = "skill aliases"

    skill = models.ForeignKey(Skill, on_delete=models.CASCADE, related_name="aliases")
    alias = models.CharField(max_length=120)
    alias_key = models.CharField(max_length=120, unique=True)  # case-folded
    case_sensitive = models.BooleanField(default=False)
    ambiguous = models.BooleanField(default=False)  # requires technical context to count

    def save(self, *args, **kwargs):
        self.alias_key = self.alias.casefold().strip()
        super().save(*args, **kwargs)


class SkillCandidate(TimeStamped):
    STATUS = [(s, s) for s in ("pending", "approved", "rejected", "merged")]
    term = models.CharField(max_length=120, unique=True)
    occurrences = models.PositiveIntegerField(default=1)
    suggested_skill = models.ForeignKey(Skill, null=True, blank=True, on_delete=models.SET_NULL)
    status = models.CharField(max_length=10, choices=STATUS, default="pending")


class Qualification(TimeStamped):
    KIND = [(k, k) for k in ("degree", "certification", "license")]
    name = models.CharField(max_length=150, unique=True)
    kind = models.CharField(max_length=15, choices=KIND)
    level = models.CharField(max_length=20, default="n/a")
    aliases = models.JSONField(default=list, blank=True)


class ProcessingRun(models.Model):
    KIND = [(k, k) for k in ("nlp_extract", "classify", "train_classifier", "trend_snapshot", "evaluation")]
    kind = models.CharField(max_length=20, choices=KIND)
    engine = models.CharField(max_length=20, default="local")
    model_name = models.CharField(max_length=120, blank=True)
    engine_version = models.CharField(max_length=40, blank=True)
    ai_provider = models.ForeignKey("online.AIProviderConfig", null=True, blank=True, on_delete=models.SET_NULL)
    params = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=12, default="running")
    items_total = models.PositiveIntegerField(default=0)
    items_ok = models.PositiveIntegerField(default=0)
    items_failed = models.PositiveIntegerField(default=0)
    metrics = models.JSONField(default=dict, blank=True)
    triggered_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-id"]


class Job(TimeStamped):
    SENIORITY = [(k, k) for k in ("intern", "junior", "mid", "senior", "lead", "principal", "unknown")]
    EMPLOYMENT = [(k, k) for k in ("full_time", "part_time", "contract", "internship", "temporary", "unknown")]
    NLP_STATUS = [(k, k) for k in ("pending", "done", "failed", "stale")]
    CAT_METHOD = [(k, k) for k in ("", "source", "rule", "model", "llm", "manual")]

    title = models.CharField(max_length=300)
    normalized_title = models.CharField(max_length=300, db_index=True)
    seniority = models.CharField(max_length=10, choices=SENIORITY, default="unknown")
    description = models.TextField(blank=True)
    company = models.ForeignKey(Company, null=True, blank=True, on_delete=models.PROTECT, related_name="jobs")
    location = models.ForeignKey(Location, null=True, blank=True, on_delete=models.PROTECT, related_name="jobs")
    source = models.ForeignKey(Source, on_delete=models.PROTECT, related_name="jobs")
    external_id = models.CharField(max_length=200, null=True, blank=True)
    url = models.URLField(max_length=1000, blank=True)
    employment_type = models.CharField(max_length=12, choices=EMPLOYMENT, default="unknown")
    exp_min_years = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)
    exp_max_years = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)
    posted_at = models.DateField(null=True, blank=True, db_index=True)
    collected_at = models.DateTimeField()
    category = models.ForeignKey(Category, null=True, blank=True, on_delete=models.SET_NULL, related_name="jobs")
    category_confidence = models.FloatField(null=True, blank=True)
    category_method = models.CharField(max_length=10, choices=CAT_METHOD, blank=True, default="")
    dedupe_hash = models.CharField(max_length=64, unique=True)
    duplicate_of = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL,
                                     related_name="near_duplicates")
    nlp_status = models.CharField(max_length=8, choices=NLP_STATUS, default="pending", db_index=True)
    nlp_error = models.CharField(max_length=300, blank=True)
    import_batch = models.ForeignKey("imports.ImportBatch", null=True, blank=True, on_delete=models.SET_NULL,
                                     related_name="jobs")
    collection_run = models.ForeignKey("online.CollectionRun", null=True, blank=True, on_delete=models.SET_NULL,
                                       related_name="jobs")
    source_skills = models.JSONField(default=list, blank=True)  # skills listed by the source file/API
    raw_record = models.JSONField(default=dict, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["source", "external_id"], condition=Q(external_id__isnull=False),
                                               name="uniq_source_external_id")]
        indexes = [models.Index(fields=["category", "posted_at"]), models.Index(fields=["location"])]
        ordering = ["-posted_at", "-id"]

    @property
    def effective_date(self):
        return self.posted_at or self.collected_at.date()


class JobSkill(models.Model):
    METHOD = [(k, k) for k in ("phrase", "pattern", "source", "model", "llm", "manual")]
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="job_skills")
    skill = models.ForeignKey(Skill, on_delete=models.CASCADE, related_name="job_skills")
    confidence = models.FloatField(default=1.0)
    method = models.CharField(max_length=8, choices=METHOD, default="phrase")
    is_required = models.BooleanField(null=True)
    evidence = models.CharField(max_length=300, blank=True)
    processing_run = models.ForeignKey(ProcessingRun, null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["job", "skill"], name="uniq_job_skill")]
        indexes = [models.Index(fields=["skill", "job"])]


class JobQualification(models.Model):
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="job_qualifications")
    qualification = models.ForeignKey(Qualification, on_delete=models.CASCADE, related_name="job_qualifications")
    field_of_study = models.CharField(max_length=150, blank=True)
    is_required = models.BooleanField(null=True)
    evidence = models.CharField(max_length=300, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["job", "qualification"], name="uniq_job_qualification")]


class CurrencyRate(TimeStamped):
    currency = models.CharField(max_length=3, unique=True)
    rate_to_base = models.DecimalField(max_digits=18, decimal_places=8,
                                       help_text="1 unit of currency = rate_to_base units of base currency")
    as_of = models.DateField()
    source = models.CharField(max_length=100, default="user-entered")


class Salary(models.Model):
    class Meta:
        verbose_name_plural = "salaries"

    PERIOD = [(k, k) for k in ("hour", "day", "week", "month", "year", "unknown")]
    job = models.OneToOneField(Job, on_delete=models.CASCADE, related_name="salary")
    min_amount = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    max_amount = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    currency = models.CharField(max_length=3, blank=True)
    period = models.CharField(max_length=8, choices=PERIOD, default="unknown")
    annual_min = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    annual_max = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    raw_text = models.CharField(max_length=300, blank=True)
    method = models.CharField(max_length=10, default="pattern")

    @property
    def annual_mid(self):
        vals = [v for v in (self.annual_min, self.annual_max) if v is not None]
        return sum(vals) / len(vals) if vals else None


class SkillAnnotation(TimeStamped):
    """Human-validated gold skill labels for a job (used to measure extraction precision/recall)."""
    job = models.OneToOneField(Job, on_delete=models.CASCADE, related_name="annotation")
    gold_skills = models.JSONField(default=list)
    notes = models.TextField(blank=True)
    annotated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
