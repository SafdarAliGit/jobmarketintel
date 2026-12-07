from django.shortcuts import get_object_or_404
from ninja import Router, Schema
from ninja.errors import HttpError

from scraping.base import adapter_catalog, get_adapter

from ..core.api_utils import auth, paginate, require
from ..core.audit import audit
from ..core.cron import is_valid
from ..core.tasks import enqueue
from ..jobs.models import Category
from . import services as svc
from .models import AIProviderConfig, CollectionRun, SearchProfile, SearchProviderConfig

router = Router(tags=["online"])


def ai_dict(p: AIProviderConfig):
    return {"id": p.id, "name": p.name, "provider": p.provider, "endpoint": p.endpoint, "model": p.model,
            "api_key": p.api_key_masked, "timeout_s": p.timeout_s, "max_rpm": p.max_rpm, "enabled": p.enabled,
            "is_default": p.is_default, "use_for_extraction": p.use_for_extraction,
            "last_validated_at": p.last_validated_at.isoformat() if p.last_validated_at else None}


def sp_dict(p: SearchProviderConfig):
    return {"id": p.id, "name": p.name, "adapter": p.adapter, "endpoint": p.endpoint,
            "credentials": p.masked_credentials() if p.credentials_encrypted else {}, "options": p.options,
            "timeout_s": p.timeout_s, "max_rpm": p.max_rpm, "enabled": p.enabled,
            "feature": get_adapter(p.adapter).feature,
            "last_validated_at": p.last_validated_at.isoformat() if p.last_validated_at else None}


def prof_dict(p: SearchProfile):
    return {"id": p.id, "name": p.name, "provider_id": p.provider_id, "provider": p.provider.name,
            "countries": p.countries, "cities": p.cities, "category_ids": p.category_ids, "keywords": p.keywords,
            "date_from": p.date_from.isoformat() if p.date_from else None,
            "date_to": p.date_to.isoformat() if p.date_to else None, "max_days_old": p.max_days_old,
            "result_limit": p.result_limit, "schedule_cron": p.schedule_cron, "enabled": p.enabled,
            "last_run_at": p.last_run_at.isoformat() if p.last_run_at else None}


@router.get("/online/catalog", auth=auth)
@require("manage_online")
def catalog(request):
    return {"search_adapters": adapter_catalog(),
            "ai_providers": [
                {"key": "ollama", "label": "Ollama (local)", "default_endpoint": "http://127.0.0.1:11434", "needs_key": False},
                {"key": "openai_compatible", "label": "OpenAI-compatible API", "default_endpoint": "", "needs_key": True},
                {"key": "anthropic", "label": "Anthropic Claude", "default_endpoint": "https://api.anthropic.com",
                 "needs_key": True, "default_model": "claude-opus-5-5"}]}


# ------------------------------------------------------------- AI providers
class AIIn(Schema):
    name: str
    provider: str
    endpoint: str = ""
    model: str = ""
    api_key: str | None = None  # None = keep existing; "" = clear
    timeout_s: int = 60
    max_rpm: int = 30
    enabled: bool = False
    is_default: bool = False
    use_for_extraction: bool = False


@router.get("/online/ai-providers", auth=auth)
@require("manage_online")
def list_ai(request):
    return [ai_dict(p) for p in AIProviderConfig.objects.order_by("name")]


@router.post("/online/ai-providers", auth=auth)
@require("manage_online")
def save_ai(request, data: AIIn, pid: int | None = None):
    if data.provider not in dict(AIProviderConfig.PROVIDERS):
        raise HttpError(400, "unknown provider")
    p = get_object_or_404(AIProviderConfig, pk=pid) if pid else AIProviderConfig()
    for f in ("name", "provider", "endpoint", "model", "timeout_s", "max_rpm", "enabled", "is_default", "use_for_extraction"):
        setattr(p, f, getattr(data, f))
    if data.api_key is not None:
        p.set_api_key(data.api_key)
    p.save()
    if p.is_default:
        AIProviderConfig.objects.exclude(pk=p.pk).update(is_default=False)
    if p.use_for_extraction:
        AIProviderConfig.objects.exclude(pk=p.pk).update(use_for_extraction=False)
    audit(request, "online.ai_provider.save", p, {k: v for k, v in data.dict().items() if k != "api_key"})
    return ai_dict(p)


@router.delete("/online/ai-providers/{pid}", auth=auth)
@require("manage_online")
def del_ai(request, pid: int):
    p = get_object_or_404(AIProviderConfig, pk=pid)
    audit(request, "online.ai_provider.delete", p)
    p.delete()
    return {"ok": True}


@router.post("/online/ai-providers/{pid}/test", auth=auth)
@require("manage_online")
def test_ai(request, pid: int):
    p = get_object_or_404(AIProviderConfig, pk=pid)
    problems = svc.validate_ai(p)
    audit(request, "online.ai_provider.test", p, {"ok": not problems})
    return {"ok": not problems, "problems": problems}


@router.get("/online/ollama-models", auth=auth)
@require("manage_online")
def ollama_models(request, endpoint: str = "http://127.0.0.1:11434"):
    from ai_engine.providers import ProviderConfig, get_provider
    from jmi_shared import netguard
    from urllib.parse import urlparse
    if not netguard.is_loopback_host(urlparse(endpoint).hostname):
        raise HttpError(400, "only local Ollama endpoints can be queried here")
    try:
        return {"models": get_provider(ProviderConfig(provider="ollama", endpoint=endpoint)).list_models()}
    except Exception as exc:  # noqa: BLE001
        return {"models": [], "error": str(exc)[:200]}


# ------------------------------------------------------------- search providers
class SPIn(Schema):
    name: str
    adapter: str
    endpoint: str = ""
    credentials: dict | None = None  # None = keep existing
    options: dict = {}
    timeout_s: int = 30
    max_rpm: int = 10
    enabled: bool = False


@router.get("/online/search-providers", auth=auth)
@require("manage_online")
def list_sp(request):
    return [sp_dict(p) for p in SearchProviderConfig.objects.order_by("name")]


@router.post("/online/search-providers", auth=auth)
@require("manage_online")
def save_sp(request, data: SPIn, pid: int | None = None):
    try:
        get_adapter(data.adapter)
    except Exception as exc:  # noqa: BLE001
        raise HttpError(400, str(exc)) from exc
    if data.max_rpm < 1 or data.max_rpm > 120:
        raise HttpError(400, "rate limit must be between 1 and 120 requests per minute")
    p = get_object_or_404(SearchProviderConfig, pk=pid) if pid else SearchProviderConfig()
    for f in ("name", "adapter", "endpoint", "options", "timeout_s", "max_rpm", "enabled"):
        setattr(p, f, getattr(data, f))
    if data.credentials is not None:
        merged = p.get_credentials() if p.pk else {}
        for k, v in data.credentials.items():
            if v is None or str(v).startswith("••••"):
                continue
            merged[k] = v
        p.set_credentials(merged)
    p.save()
    audit(request, "online.search_provider.save", p, {k: v for k, v in data.dict().items() if k != "credentials"})
    return sp_dict(p)


@router.delete("/online/search-providers/{pid}", auth=auth)
@require("manage_online")
def del_sp(request, pid: int):
    p = get_object_or_404(SearchProviderConfig, pk=pid)
    audit(request, "online.search_provider.delete", p)
    p.delete()
    return {"ok": True}


@router.post("/online/search-providers/{pid}/test", auth=auth)
@require("manage_online")
def test_sp(request, pid: int):
    p = get_object_or_404(SearchProviderConfig, pk=pid)
    problems = svc.validate_search(p)
    audit(request, "online.search_provider.test", p, {"ok": not problems})
    return {"ok": not problems, "problems": problems}


# ------------------------------------------------------------- profiles
class ProfileIn(Schema):
    name: str
    provider_id: int
    countries: list[str] = []
    cities: list[str] = []
    category_ids: list[int] = []
    keywords: list[str] = []
    date_from: str | None = None
    date_to: str | None = None
    max_days_old: int | None = None
    result_limit: int = 100
    schedule_cron: str = ""
    enabled: bool = False


@router.get("/online/profiles", auth=auth)
@require("manage_online")
def list_profiles(request):
    return [prof_dict(p) for p in SearchProfile.objects.select_related("provider").order_by("name")]


@router.post("/online/profiles", auth=auth)
@require("manage_online")
def save_profile(request, data: ProfileIn, pid: int | None = None):
    if data.schedule_cron and not is_valid(data.schedule_cron):
        raise HttpError(400, "invalid cron expression (5 fields: minute hour day month weekday)")
    p = get_object_or_404(SearchProfile, pk=pid) if pid else SearchProfile()
    p.provider = get_object_or_404(SearchProviderConfig, pk=data.provider_id)
    for f in ("name", "countries", "cities", "keywords", "max_days_old", "result_limit", "schedule_cron", "enabled"):
        setattr(p, f, getattr(data, f))
    p.category_ids = list(Category.objects.filter(id__in=data.category_ids).values_list("id", flat=True))
    from datetime import date
    p.date_from = date.fromisoformat(data.date_from) if data.date_from else None
    p.date_to = date.fromisoformat(data.date_to) if data.date_to else None
    p.keywords = [k.strip() for k in p.keywords if k.strip()]
    p.countries = [c.strip().upper() for c in p.countries if c.strip()]
    p.save()
    audit(request, "online.profile.save", p, data.dict())
    return prof_dict(p)


@router.delete("/online/profiles/{pid}", auth=auth)
@require("manage_online")
def del_profile(request, pid: int):
    p = get_object_or_404(SearchProfile, pk=pid)
    audit(request, "online.profile.delete", p)
    p.delete()
    return {"ok": True}


@router.post("/online/profiles/{pid}/run", auth=auth)
@require("run_collection")
def run_profile(request, pid: int):
    from jmi_shared import netguard
    p = get_object_or_404(SearchProfile.objects.select_related("provider"), pk=pid)
    feature = get_adapter(p.provider.adapter).feature
    if not netguard.feature_allowed(feature):
        raise HttpError(409, f"online feature '{feature}' is disabled — enable and validate online mode first")
    problems = svc.validate_profile(p)
    if problems:
        raise HttpError(400, "; ".join(problems))
    t = enqueue("online.collect", {"profile_id": p.id}, user=request.user, priority=4, max_attempts=1)
    audit(request, "online.collect", p)
    return {"task_id": t.id}


@router.get("/online/runs", auth=auth)
@require("manage_online")
def runs(request, page: int = 1, page_size: int = 25):
    res = paginate(CollectionRun.objects.select_related("profile"), page, page_size)
    res["items"] = [{"id": r.id, "profile": r.profile.name, "status": r.status, "fetched": r.fetched,
                     "new_jobs": r.new_jobs, "duplicates": r.duplicates, "errors": r.errors,
                     "error": r.error_message[:500], "requests": r.request_log[-20:],
                     "started_at": r.started_at.isoformat(),
                     "finished_at": r.finished_at.isoformat() if r.finished_at else None} for r in res["items"]]
    return res


# ------------------------------------------------------------- online mode
class OnlineIn(Schema):
    enable: bool
    external_ai: bool = False
    search_api: bool = False
    scraping: bool = False


@router.post("/online/mode", auth=auth)
@require("manage_online")
def set_mode(request, data: OnlineIn):
    res = svc.set_online(data.enable, {"external_ai": data.external_ai, "search_api": data.search_api,
                                       "scraping": data.scraping})
    audit(request, "online.enable" if data.enable else "online.disable", changes={
        "requested": data.dict(), "result_online_mode": res["online_mode"], "ok": res["ok"]})
    return res


@router.post("/online/validate", auth=auth)
@require("manage_online")
def validate_only(request, data: OnlineIn):
    return svc.run_validation({"external_ai": data.external_ai, "search_api": data.search_api, "scraping": data.scraping})
