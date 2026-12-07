import csv
import io

from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from ninja import File, Router, Schema
from ninja.errors import HttpError
from ninja.files import UploadedFile

from ..analytics.reports import csv_safe
from ..core.api_utils import auth, paginate, require
from ..core.audit import audit
from ..core.models import AppSettings
from ..core.tasks import enqueue
from .models import ImportBatch, ImportMapping
from .services import ImportFailure, preview, resolve_mapping, save_upload, validate

router = Router(tags=["imports"])


def batch_dict(b: ImportBatch):
    return {"id": b.id, "file": b.original_filename, "kind": b.file_kind, "size": b.file_size, "status": b.status,
            "rows_total": b.rows_total, "rows_imported": b.rows_imported, "rows_duplicate": b.rows_duplicate,
            "rows_error": b.rows_error, "message": b.error_message,
            "uploaded_by": b.uploaded_by.username if b.uploaded_by else None,
            "mapping": b.mapping.name if b.mapping else None, "task_id": b.task_id,
            "created_at": b.created_at.isoformat(), "finished_at": b.finished_at.isoformat() if b.finished_at else None}


def _guard():
    if not AppSettings.get().file_import_enabled:
        raise HttpError(403, "file import is disabled in settings")


@router.post("/imports/upload", auth=auth)
@require("import_data")
def upload(request, file: File[UploadedFile]):
    _guard()
    try:
        b = save_upload(file, request.user)
    except ImportFailure as exc:
        raise HttpError(400, str(exc)) from exc
    audit(request, "import.upload", b, {"file": b.original_filename, "sha256": b.file_sha256})
    try:
        return preview(b)
    except ImportFailure as exc:
        b.status, b.error_message = "failed", str(exc)
        b.save()
        raise HttpError(400, str(exc)) from exc


class PreviewIn(Schema):
    options: dict = {}


@router.post("/imports/{bid}/preview", auth=auth)
@require("import_data")
def re_preview(request, bid: int, data: PreviewIn):
    b = get_object_or_404(ImportBatch, pk=bid)
    try:
        return preview(b, data.options)
    except ImportFailure as exc:
        raise HttpError(400, str(exc)) from exc


class MappingIn(Schema):
    mapping_id: int | None = None
    column_map: dict = {}
    required_fields: list[str] = ["title"]
    options: dict = {}
    save_as: str | None = None
    file_kind: str = "any"


@router.post("/imports/{bid}/validate", auth=auth)
@require("import_data")
def do_validate(request, bid: int, data: MappingIn):
    b = get_object_or_404(ImportBatch, pk=bid)
    payload = data.dict()
    payload["save_as"] = None
    column_map, required, options, _ = resolve_mapping(payload, request.user)
    try:
        return validate(b, column_map, required, options)
    except ImportFailure as exc:
        raise HttpError(400, str(exc)) from exc


@router.post("/imports/{bid}/commit", auth=auth)
@require("import_data")
def commit(request, bid: int, data: MappingIn):
    _guard()
    with transaction.atomic():
        b = ImportBatch.objects.select_for_update().get(pk=bid)
        if b.status not in ("uploaded", "failed"):
            raise HttpError(400, f"batch is already {b.status}")
        column_map, required, options, mapping = resolve_mapping(data.dict(), request.user)
        b.mapping = mapping
        b.mapping_snapshot = {"column_map": column_map, "required_fields": required, "options": options}
        b.status = "validating"
        b.save()
        t = enqueue("imports.run", {"batch_id": b.id}, user=request.user, priority=3, max_attempts=1)
        ImportBatch.objects.filter(pk=b.pk).update(task=t)
    audit(request, "import.commit", b, {"mapping": b.mapping_snapshot})
    b.refresh_from_db()
    return batch_dict(b)


@router.get("/imports", auth=auth)
@require("import_data")
def batches(request, page: int = 1, page_size: int = 25):
    res = paginate(ImportBatch.objects.select_related("uploaded_by", "mapping"), page, page_size)
    res["items"] = [batch_dict(b) for b in res["items"]]
    return res


@router.get("/imports/{bid}", auth=auth)
@require("import_data")
def batch_detail(request, bid: int):
    b = get_object_or_404(ImportBatch, pk=bid)
    d = batch_dict(b)
    d["mapping_snapshot"] = b.mapping_snapshot
    d["errors"] = [{"row": e.row_number, "field": e.field, "code": e.code, "message": e.message}
                   for e in b.row_errors.all()[:500]]
    d["error_count"] = b.row_errors.count()
    if b.task:
        d["task"] = {"status": b.task.status, "progress": b.task.progress, "message": b.task.message,
                     "error": b.task.error[:500]}
    return d


@router.get("/imports/{bid}/errors.csv", auth=auth)
@require("import_data")
def errors_csv(request, bid: int):
    b = get_object_or_404(ImportBatch, pk=bid)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["row", "field", "code", "message", "raw_row"])
    for e in b.row_errors.all():
        w.writerow([e.row_number, csv_safe(e.field), e.code, csv_safe(e.message), csv_safe(str(e.raw_row)[:2000])])
    resp = HttpResponse(buf.getvalue().encode("utf-8-sig"), content_type="text/csv")
    resp["Content-Disposition"] = f'attachment; filename="import-{b.id}-errors.csv"'
    return resp


@router.delete("/imports/{bid}", auth=auth)
@require("import_data", "edit_jobs")
def delete_batch(request, bid: int):
    b = get_object_or_404(ImportBatch, pk=bid)
    n = b.jobs.count()
    with transaction.atomic():
        b.jobs.all().delete()
        b.status = "cancelled"
        b.save(update_fields=["status"])
    audit(request, "import.delete_jobs", b, {"jobs_deleted": n})
    enqueue("analytics.snapshot", {}, priority=8)
    return {"ok": True, "jobs_deleted": n}


@router.get("/import-mappings", auth=auth)
@require("import_data")
def mappings(request):
    return [{"id": m.id, "name": m.name, "file_kind": m.file_kind, "column_map": m.column_map,
             "required_fields": m.required_fields, "options": m.options, "updated_at": m.updated_at.isoformat()}
            for m in ImportMapping.objects.order_by("name")]


@router.delete("/import-mappings/{mid}", auth=auth)
@require("import_data")
def delete_mapping(request, mid: int):
    ImportMapping.objects.filter(pk=mid).delete()
    return {"ok": True}
