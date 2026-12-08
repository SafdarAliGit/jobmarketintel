from __future__ import annotations

import hashlib
import re
from datetime import date
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from data_import.dedupe import dedupe_hash
from data_import.mapping import process_frame, suggest_mapping, validate_mapping
from data_import.normalize import normalize_company, resolve_location
from data_import.readers import ReadError, detect_kind, read_file
from data_import.schema import DEFAULT_REQUIRED, TARGET_FIELDS
from jmi_shared.paths import get_paths

from ..jobs.models import Job
from ..jobs.services import EntityCache, resolve_category
from .models import ImportBatch, ImportMapping, ImportRowError

ALLOWED_EXT = {".csv", ".tsv", ".txt", ".json", ".jsonl", ".ndjson", ".xlsx", ".xlsm"}


class ImportFailure(ValueError):
    pass


def _safe_name(name: str) -> str:
    base = Path(name).name
    return re.sub(r"[^A-Za-z0-9._-]+", "_", base)[:120] or "upload"


def save_upload(uploaded, user) -> ImportBatch:
    name = uploaded.name or "upload"
    ext = Path(name).suffix.lower()
    if ext not in ALLOWED_EXT:
        raise ImportFailure(f"unsupported file type '{ext}'. Use CSV, JSON or XLSX.")
    if uploaded.size > settings.JMI_MAX_IMPORT_BYTES:
        raise ImportFailure(f"file too large (max {settings.JMI_MAX_IMPORT_BYTES // (1024 * 1024)} MB)")
    if uploaded.size == 0:
        raise ImportFailure("file is empty")
    head = b""
    h = hashlib.sha256()
    chunks = []
    for chunk in uploaded.chunks():
        if not head:
            head = chunk[:64]
        h.update(chunk)
        chunks.append(chunk)
    try:
        kind = detect_kind(name, head)
    except ReadError as exc:
        raise ImportFailure(str(exc)) from exc
    sha = h.hexdigest()
    dest_dir = get_paths().uploads / timezone.now().strftime("%Y/%m")
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"{sha[:16]}_{_safe_name(name)}"
    if not dest.exists():
        with open(dest, "wb") as fh:
            for c in chunks:
                fh.write(c)
    return ImportBatch.objects.create(original_filename=name[:255], file_kind=kind, file_size=uploaded.size,
                                      file_sha256=sha, stored_path=str(dest), uploaded_by=user)


def previous_imports_of(batch: ImportBatch):
    return ImportBatch.objects.filter(file_sha256=batch.file_sha256, status="done").exclude(pk=batch.pk)


def preview(batch: ImportBatch, options: dict | None = None, rows: int = 20) -> dict:
    options = options or {}
    try:
        df, info = read_file(batch.stored_path, batch.file_kind, options)
    except ReadError as exc:
        raise ImportFailure(str(exc)) from exc
    sample = df.head(rows).to_dict(orient="records")
    return {"batch_id": batch.id, "kind": batch.file_kind, "rows_total": int(len(df)), "columns": info["columns"],
            "info": {k: v for k, v in info.items() if k != "columns"}, "sample": sample,
            "suggested_mapping": suggest_mapping(info["columns"]),
            "previously_imported": [{"id": b.id, "date": b.finished_at.isoformat() if b.finished_at else None}
                                    for b in previous_imports_of(batch)[:5]],
            "target_fields": [{"name": k, "label": v["label"], "type": v["type"],
                               "required_default": k in DEFAULT_REQUIRED} for k, v in TARGET_FIELDS.items()]}


def _row_identity(record: dict, cache_loc: dict) -> tuple[str, dict]:
    loc = resolve_location(record)
    lk = "|".join([loc["city"].lower(), loc["region"].lower(), loc["country_code"], loc["remote_type"]])
    h = dedupe_hash(record.get("title", ""), normalize_company(record.get("company", "")), lk,
                    record.get("posted_at") or None, record.get("url"), record.get("description"))
    return h, loc


def analyse(batch: ImportBatch, column_map: dict, required: list[str], options: dict, limit_errors: int = 500):
    """Validate the whole file. Returns (summary, row_results, problems, hashes)."""
    try:
        df, info = read_file(batch.stored_path, batch.file_kind, options)
    except ReadError as exc:
        raise ImportFailure(str(exc)) from exc
    problems = validate_mapping(column_map, info["columns"], required)
    if problems:
        raise ImportFailure("; ".join(problems))
    offset = 2 + int(options.get("skip_rows", 0)) + int(options.get("header_row", 0)) if batch.file_kind != "json" else 1
    results = list(process_frame(df, column_map, required, options, row_offset=offset))
    seen: dict[str, int] = {}
    hashes: dict[int, tuple[str, dict]] = {}
    valid_hashes = []
    for rr in results:
        if not rr.ok:
            continue
        h, loc = _row_identity(rr.record, {})
        if h in seen:
            rr.errors.append({"field": "", "code": "duplicate",
                              "message": f"duplicate of row {seen[h]} in this file"})
            continue
        seen[h] = rr.row_number
        hashes[rr.row_number] = (h, loc)
        valid_hashes.append(h)
    existing = set()
    for i in range(0, len(valid_hashes), 500):
        existing.update(Job.objects.filter(dedupe_hash__in=valid_hashes[i:i + 500]).values_list("dedupe_hash", flat=True))
    ext_ids = [rr.record.get("external_id") for rr in results if rr.ok and rr.record.get("external_id")]
    existing_ext = set()
    src_name = options.get("source_name") or "File import"
    for i in range(0, len(ext_ids), 500):
        existing_ext.update(Job.objects.filter(source__name=src_name, external_id__in=ext_ids[i:i + 500])
                            .values_list("external_id", flat=True))
    for rr in results:
        if rr.ok and (hashes[rr.row_number][0] in existing or
                      (rr.record.get("external_id") and rr.record["external_id"] in existing_ext)):
            rr.errors.append({"field": "", "code": "duplicate", "message": "already in database"})
    dup = sum(1 for rr in results if any(e["code"] == "duplicate" for e in rr.errors))
    err = sum(1 for rr in results if rr.errors and not any(e["code"] == "duplicate" for e in rr.errors))
    valid = sum(1 for rr in results if rr.ok)
    probs = []
    for rr in results:
        for e in rr.errors + rr.warnings:
            if len(probs) >= limit_errors:
                break
            probs.append({"row": rr.row_number, **e})
    summary = {"rows_total": len(results), "valid": valid, "duplicates": dup, "errors": err,
               "warnings": sum(len(rr.warnings) for rr in results)}
    return summary, results, probs, hashes


def validate(batch: ImportBatch, column_map: dict, required: list[str], options: dict) -> dict:
    summary, results, probs, _ = analyse(batch, column_map, required, options)
    preview_rows = [rr.record for rr in results if rr.ok][:20]
    return {**summary, "problems": probs, "mapped_preview": preview_rows}


def resolve_mapping(payload: dict, user) -> tuple[dict, list[str], dict, ImportMapping | None]:
    mapping = None
    if payload.get("mapping_id"):
        mapping = ImportMapping.objects.get(pk=payload["mapping_id"])
        column_map, required, options = mapping.column_map, mapping.required_fields, mapping.options
    else:
        column_map = payload.get("column_map") or {}
        required = payload.get("required_fields") or list(DEFAULT_REQUIRED)
        options = payload.get("options") or {}
    if payload.get("save_as"):
        mapping, _ = ImportMapping.objects.update_or_create(name=payload["save_as"][:120], defaults={
            "column_map": column_map, "required_fields": required, "options": options,
            "file_kind": payload.get("file_kind", "any"), "created_by": user})
    return column_map, required, options, mapping


def run_import(batch: ImportBatch, progress=None) -> dict:
    snap = batch.mapping_snapshot
    column_map, required, options = snap["column_map"], snap["required_fields"], snap.get("options", {})
    batch.status, batch.started_at = "importing", timezone.now()
    batch.save(update_fields=["status", "started_at"])
    summary, results, _, hashes = analyse(batch, column_map, required, options, limit_errors=0)
    ImportRowError.objects.filter(batch=batch).delete()
    errs = []
    for rr in results:
        for e in rr.errors + rr.warnings:
            errs.append(ImportRowError(batch=batch, row_number=rr.row_number, field=e["field"][:80], code=e["code"][:20],
                                       message=e["message"][:500], raw_row=rr.raw if e in rr.errors else {}))
    for i in range(0, len(errs), 1000):
        ImportRowError.objects.bulk_create(errs[i:i + 1000])
    cache = EntityCache()
    default_source = options.get("source_name") or "File import"
    now = timezone.now()
    created_ids = []
    valid = [rr for rr in results if rr.ok]
    cat_cache: dict[str, object] = {}
    for i in range(0, len(valid), 500):
        chunk = valid[i:i + 500]
        objs = []
        with transaction.atomic():
            for rr in chunk:
                rec = rr.record
                h, loc = hashes[rr.row_number]
                cat = None
                craw = rec.get("category_raw") or ""
                if craw:
                    if craw not in cat_cache:
                        cat_cache[craw] = resolve_category(craw)
                    cat = cat_cache[craw]
                desc = rec.get("description") or ""
                if rec.get("experience_raw"):
                    desc = f"{desc}\n\nExperience: {rec['experience_raw']}"
                objs.append(Job(
                    title=rec["title"][:300], normalized_title=rec["title"].lower()[:300],
                    seniority=rec.get("seniority") or "unknown", description=desc,
                    company=cache.company(rec.get("company", "")), location=cache.location(loc),
                    source=cache.source(rec.get("source_name") or default_source),
                    external_id=(rec.get("external_id") or None), url=rec.get("url") or "",
                    employment_type=rec.get("employment_type") or "unknown",
                    posted_at=date.fromisoformat(rec["posted_at"]) if rec.get("posted_at") else None,
                    collected_at=now, category=cat, category_method="source" if cat else "",
                    category_confidence=1.0 if cat else None, dedupe_hash=h, nlp_status="pending",
                    import_batch=batch, source_skills=rec.get("skills_raw") or [],
                    raw_record={**rr.raw, "_mapped": {k: v for k, v in rec.items() if k != "description"}}))
            Job.objects.bulk_create(objs, ignore_conflicts=True)
        created_ids.extend(Job.objects.filter(import_batch=batch, dedupe_hash__in=[o.dedupe_hash for o in objs])
                           .values_list("id", flat=True))
        if progress:
            progress(int(60 * (i + len(chunk)) / max(1, len(valid))), f"imported {i + len(chunk)}/{len(valid)} rows")
    # Count from the database, not just this run: if the task is retried after a crash, jobs inserted by the
    # earlier attempt are reported as duplicates by analyse() but still belong to this batch.
    owned = batch.jobs.count()
    batch.rows_total = summary["rows_total"]
    batch.rows_imported = owned
    batch.rows_duplicate = max(0, summary["duplicates"] + len(valid) - owned)
    batch.rows_error = summary["errors"]
    batch.status = "processing"
    batch.save()
    # Every job of this batch still awaiting NLP, including ones left unprocessed by an interrupted attempt.
    pending = list(batch.jobs.filter(nlp_status__in=["pending", "stale", "failed"]).values_list("id", flat=True))
    return {"job_ids": pending, "created_ids": created_ids, **summary}
