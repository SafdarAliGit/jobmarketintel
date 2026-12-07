from django.db import models

from jmi_shared.secrets import decrypt_str, encrypt_str, mask


class AIProviderConfig(models.Model):
    PROVIDERS = [(k, k) for k in ("local", "ollama", "openai_compatible", "anthropic")]
    name = models.CharField(max_length=100, unique=True)
    provider = models.CharField(max_length=20, choices=PROVIDERS)
    endpoint = models.CharField(max_length=300, blank=True)
    model = models.CharField(max_length=120, blank=True)
    api_key_encrypted = models.TextField(blank=True)
    timeout_s = models.PositiveIntegerField(default=60)
    max_rpm = models.PositiveIntegerField(default=30)
    enabled = models.BooleanField(default=False)
    is_default = models.BooleanField(default=False)
    use_for_extraction = models.BooleanField(default=False)
    last_validated_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def set_api_key(self, value: str):
        self.api_key_encrypted = encrypt_str(value)

    def get_api_key(self) -> str:
        return decrypt_str(self.api_key_encrypted)

    @property
    def api_key_masked(self):
        return mask(self.get_api_key()) if self.api_key_encrypted else ""


class SearchProviderConfig(models.Model):
    name = models.CharField(max_length=100, unique=True)
    adapter = models.CharField(max_length=40)
    endpoint = models.CharField(max_length=300, blank=True)
    credentials_encrypted = models.TextField(blank=True)
    options = models.JSONField(default=dict, blank=True)
    timeout_s = models.PositiveIntegerField(default=30)
    max_rpm = models.PositiveIntegerField(default=10)
    enabled = models.BooleanField(default=False)
    source = models.OneToOneField("jobs.Source", null=True, blank=True, on_delete=models.SET_NULL)
    last_validated_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def set_credentials(self, creds: dict):
        import json
        self.credentials_encrypted = encrypt_str(json.dumps(creds)) if creds else ""

    def get_credentials(self) -> dict:
        import json
        raw = decrypt_str(self.credentials_encrypted)
        return json.loads(raw) if raw else {}

    def masked_credentials(self) -> dict:
        return {k: mask(str(v)) for k, v in self.get_credentials().items()}


class SearchProfile(models.Model):
    name = models.CharField(max_length=100, unique=True)
    provider = models.ForeignKey(SearchProviderConfig, on_delete=models.CASCADE, related_name="profiles")
    countries = models.JSONField(default=list, blank=True)
    cities = models.JSONField(default=list, blank=True)
    category_ids = models.JSONField(default=list, blank=True)
    keywords = models.JSONField(default=list, blank=True)
    date_from = models.DateField(null=True, blank=True)
    date_to = models.DateField(null=True, blank=True)
    max_days_old = models.PositiveIntegerField(null=True, blank=True)
    result_limit = models.PositiveIntegerField(default=100)
    schedule_cron = models.CharField(max_length=100, blank=True)
    enabled = models.BooleanField(default=False)
    last_run_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class CollectionRun(models.Model):
    profile = models.ForeignKey(SearchProfile, on_delete=models.CASCADE, related_name="runs")
    status = models.CharField(max_length=12, default="running")
    fetched = models.PositiveIntegerField(default=0)
    new_jobs = models.PositiveIntegerField(default=0)
    duplicates = models.PositiveIntegerField(default=0)
    errors = models.PositiveIntegerField(default=0)
    request_log = models.JSONField(default=list, blank=True)
    error_message = models.TextField(blank=True)
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-id"]
