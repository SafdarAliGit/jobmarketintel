from __future__ import annotations

from datetime import date

import pandas as pd
from django.db import transaction
from django.utils import timezone

from ai_engine.providers import ProviderConfig, get_provider
from data_import.dedupe import dedupe_hash
from data_import.mapping import process_frame
from data_import.normalize import normalize_company, resolve_location
from data_import.schema import TARGET_FIELDS
from jmi_shared import netguard
from scraping.base import SearchRequest, get_adapter

from ..core.models import AppSettings
from ..jobs.models import Job
from ..jobs.services import EntityCache, resolve_category
from .models import AIProviderConfig, CollectionRun, SearchProfile, SearchProviderConfig


class OnlineDisabled(RuntimeError):
    pass


def adapter_for(cfg: SearchProviderConfig):
    cls = get_adapter(cfg.adapter)
    return cls(cfg.endpoint, cfg.get_credentials(), cfg.options, timeout_s=cfg.timeout_s, max_rpm=cfg.max_rpm)


def provider_for(cfg: AIProviderConfig):
    return get_provider(ProviderConfig(provider=cfg.provider, endpoint=cfg.endpoint, model=cfg.model,
                                       api_key=cfg.get_api_key() if cfg.api_key_encrypted else "",
                                       timeout_s=cfg.timeout_s))


def validate_ai(cfg: AIProviderConfig, live: bool = True) -> list[str]:
    if cfg.provider == "local":
        return []
    if cfg.provider in ("openai_compatible", "anthropic") and not cfg.api_key_encrypted and \
            not netguard.is_loopback_host((cfg.endpoint or "").split("//")[-1].split("/")[0].split(":")[0]):
        return ["API key is required"]
    prov = provider_for(cfg)
    if not live:
        return []
    with netguard.temporarily_allow("external_ai"):
        return prov.validate()


def validate_search(cfg: SearchProviderConfig, live: bool = True) -> list[str]:
    try:
        ad = adapter_for(cfg)
    except Exception as exc:  # noqa: BLE001
        return [str(exc)]
    problems = ad.validate_config()
    if problems or not live:
        return problems
    try:
        with netguard.temporarily_allow(ad.feature):
            ad.test_connection()
    except Exception as exc:  # noqa: BLE001
        problems.append(f"connection test failed: {str(exc)[:300]}")
    return problems


def validate_profile(p: SearchProfile) -> list[str]:
    from ..core.cron import is_valid
    problems = []
    if not p.keywords:
        problems.append("at least one keyword is required")
    if p.result_limit <= 0 or p.result_limit > 10000:
        problems.append("result limit must be between 1 and 10000")
    if p.date_from and p.date_to and p.date_from > p.date_to:
        problems.append("date range is inverted")
    if p.schedule_cron and not is_valid(p.schedule_cron):
        problems.append(f"invalid cron schedule '{p.schedule_cron}'")
    if not p.provider.enabled:
        problems.append(f"provider '{p.provider.name}' is disabled")
    return problems


def run_validation(features: dict, live: bool = True) -> dict:
    """Validate everything required by the requested features. Returns {ok, items}."""
    items = []
    if features.get("external_ai"):
        provs = AIProviderConfig.objects.filter(enabled=True).exclude(provider="local")
        if not provs:
            items.append({"type": "ai", "name": "AI providers", "ok": False,
                          "problems": ["External AI enabled but no external AI provider is configured and enabled"]})
        for p in provs:
            pr = validate_ai(p, live)
            items.append({"type": "ai", "name": p.name, "ok": not pr, "problems": pr})
            if not pr:
                AIProviderConfig.objects.filter(pk=p.pk).update(last_validated_at=timezone.now())
    for feat, label in (("search_api", "Job search APIs"), ("scraping", "Web scraping")):
        if not features.get(feat):
            continue
        provs = [p for p in SearchProviderConfig.objects.filter(enabled=True)
                 if get_adapter(p.adapter).feature == feat]
        if not provs:
            items.append({"type": "search", "name": label, "ok": False,
                          "problems": [f"{label} enabled but no matching provider is configured and enabled"]})
        for p in provs:
            pr = validate_search(p, live)
            items.append({"type": "search", "name": p.name, "ok": not pr, "problems": pr})
            if not pr:
                SearchProviderConfig.objects.filter(pk=p.pk).update(last_validated_at=timezone.now())
            for prof in p.profiles.filter(enabled=True):
                pp = validate_profile(prof)
                items.append({"type": "profile", "name": prof.name, "ok": not pp, "problems": pp})
    if not any(features.values()):
        items.append({"type": "mode", "name": "Online mode", "ok": False,
                      "problems": ["select at least one online feature (external AI, search APIs or scraping)"]})
    return {"ok": all(i["ok"] for i in items), "items": items}


def set_online(enable: bool, features: dict, live: bool = True) -> dict:
    s = AppSettings.get()
    if not enable:
        s.online_mode = False
        s.save()
        return {"ok": True, "online_mode": False, "items": []}
    report = run_validation(features, live)
    s.online_validation_report = report["items"]
    if report["ok"]:
        s.online_mode = True
        s.external_ai_enabled = bool(features.get("external_ai"))
        s.search_api_enabled = bool(features.get("search_api"))
        s.scraping_enabled = bool(features.get("scraping"))
        s.online_validated_at = timezone.now()
    s.save()
    return {**report, "online_mode": s.online_mode}


# ------------------------------------------------------------------ collection
def _identity_map():
    return {k: k for k in TARGET_FIELDS}


def ingest(records: list[dict], source_name: str, source_kind: str, run: CollectionRun | None = None) -> dict:
    if not records:
        return {"new": 0, "duplicates": 0, "errors": 0}
    df = pd.DataFrame([{k: ("; ".join(map(str, v)) if isinstance(v, list) else ("" if v is None else str(v)))
                        for k, v in r.items() if k in TARGET_FIELDS} for r in records]).fillna("")
    cols = [c for c in TARGET_FIELDS if c in df.columns]
    results = list(process_frame(df, {c: c for c in cols}, ["title"], {}, row_offset=1))
    cache = EntityCache()
    now = timezone.now()
    new = dup = err = 0
    new_ids = []
    with transaction.atomic():
        for rr in results:
            if not rr.ok:
                err += 1
                continue
            rec = rr.record
            loc = resolve_location(rec)
            lk = "|".join([loc["city"].lower(), loc["region"].lower(), loc["country_code"], loc["remote_type"]])
            h = dedupe_hash(rec["title"], normalize_company(rec.get("company", "")), lk, rec.get("posted_at") or None,
                            rec.get("url"), rec.get("description"))
            src = cache.source(rec.get("source_name") or source_name, source_kind)
            ext = rec.get("external_id") or None
            if Job.objects.filter(dedupe_hash=h).exists() or (ext and Job.objects.filter(source=src, external_id=ext).exists()):
                dup += 1
                continue
            cat = resolve_category(rec.get("category_raw", ""))
            job = Job.objects.create(
                title=rec["title"][:300], normalized_title=rec["title"].lower()[:300], description=rec.get("description", ""),
                company=cache.company(rec.get("company", "")), location=cache.location(loc), source=src, external_id=ext,
                url=rec.get("url", ""), employment_type=rec.get("employment_type") or "unknown",
                posted_at=date.fromisoformat(rec["posted_at"]) if rec.get("posted_at") else None, collected_at=now,
                category=cat, category_method="source" if cat else "", category_confidence=1.0 if cat else None,
                dedupe_hash=h, collection_run=run, source_skills=rec.get("skills_raw") or [],
                raw_record={"_mapped": {k: v for k, v in rec.items() if k != "description"}})
            new_ids.append(job.id)
            new += 1
    return {"new": new, "duplicates": dup, "errors": err, "job_ids": new_ids}


def collect(profile: SearchProfile, progress=None) -> CollectionRun:
    cfg = profile.provider
    ad = adapter_for(cfg)
    if not netguard.feature_allowed(ad.feature):
        raise OnlineDisabled(f"'{ad.feature}' is disabled — enable online mode in Settings first")
    if ad.max_requests_per_day:
        since = timezone.now() - timezone.timedelta(days=1)
        recent = CollectionRun.objects.filter(profile__provider=cfg, started_at__gte=since).count()
        if recent >= ad.max_requests_per_day:
            raise OnlineDisabled(f"{cfg.name} allows at most {ad.max_requests_per_day} runs per day")
    run = CollectionRun.objects.create(profile=profile)
    if cfg.source is None:
        from ..jobs.models import Source
        cfg.source, _ = Source.objects.get_or_create(name=cfg.name[:150], defaults={
            "kind": "scraper" if ad.feature == "scraping" else "search_api", "base_url": ad.endpoint[:200],
            "terms_notes": ad.terms_note})
        cfg.save(update_fields=["source"])
    req = SearchRequest(keywords=profile.keywords, countries=profile.countries, cities=profile.cities,
                        date_from=profile.date_from.isoformat() if profile.date_from else None,
                        date_to=profile.date_to.isoformat() if profile.date_to else None,
                        max_days_old=profile.max_days_old, limit=profile.result_limit)
    records = []
    try:
        for rec in ad.search(req):
            p = rec.get("posted_at")
            if p and ((profile.date_from and p < profile.date_from.isoformat()) or
                      (profile.date_to and p > profile.date_to.isoformat())):
                continue
            records.append(rec)
            if progress and len(records) % 25 == 0:
                progress(min(70, int(70 * len(records) / max(1, profile.result_limit))), f"fetched {len(records)}")
        res = ingest(records, cfg.source.name, cfg.source.kind, run)
        run.status = "done"
        run.fetched, run.new_jobs, run.duplicates, run.errors = len(records), res["new"], res["duplicates"], res["errors"]
        run._new_ids = res["job_ids"]
    except Exception as exc:
        run.status, run.error_message = "failed", str(exc)[:2000]
        run._new_ids = []
        if records:
            res = ingest(records, cfg.source.name, cfg.source.kind, run)
            run.fetched, run.new_jobs, run.duplicates = len(records), res["new"], res["duplicates"]
            run._new_ids = res["job_ids"]
    run.request_log = ad.log[-200:]
    run.finished_at = timezone.now()
    run.save()
    SearchProfile.objects.filter(pk=profile.pk).update(last_run_at=timezone.now())
    return run
