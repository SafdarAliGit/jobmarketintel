"""Column mapping, transforms, type coercion and validation."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

import pandas as pd
from rapidfuzz import fuzz, process

from ai_engine.preprocessing import clean as clean_html

from .normalize import normalize_employment, normalize_remote, normalize_seniority
from .schema import DEFAULT_REQUIRED, TARGET_FIELDS


class MappingError(ValueError):
    pass


@dataclass
class RowResult:
    row_number: int
    record: dict
    errors: list[dict] = field(default_factory=list)   # fatal → row rejected
    warnings: list[dict] = field(default_factory=list)  # value dropped, row kept
    raw: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not self.errors


def suggest_mapping(columns: list[str], threshold: int = 82) -> dict[str, str]:
    """Best-effort suggestion target_field → column, each column used at most once."""
    norm = {c: re.sub(r"[_\-.]+", " ", c).strip().lower() for c in columns}
    scored = []
    for target, meta in TARGET_FIELDS.items():
        for col, n in norm.items():
            best = process.extractOne(n, meta["synonyms"], scorer=fuzz.token_sort_ratio)
            score = best[1] if best else 0
            if n in meta["synonyms"]:
                score = 101
            scored.append((score, target, col))
    scored.sort(reverse=True)
    used_t, used_c, out = set(), set(), {}
    for score, target, col in scored:
        if score < threshold or target in used_t or col in used_c:
            continue
        out[target] = col
        used_t.add(target)
        used_c.add(col)
    return out


def validate_mapping(column_map: dict, columns: list[str], required: list[str]) -> list[str]:
    problems = []
    for target, spec in column_map.items():
        if target not in TARGET_FIELDS:
            problems.append(f"unknown target field '{target}'")
            continue
        spec = _spec(spec)
        if spec.get("column") and spec["column"] not in columns:
            problems.append(f"column '{spec['column']}' (for {target}) not found in file")
        for col in re.findall(r"\{([^}]+)\}", spec.get("template", "")):
            if col not in columns:
                problems.append(f"template column '{col}' (for {target}) not found in file")
        for t in spec.get("transforms", []):
            try:
                _check_transform(t)
            except MappingError as exc:
                problems.append(f"{target}: {exc}")
    for r in required:
        if r not in TARGET_FIELDS:
            problems.append(f"required field '{r}' is not a known field")
        elif r not in column_map:
            problems.append(f"required field '{r}' is not mapped")
    return problems


def _spec(spec) -> dict:
    if isinstance(spec, str):
        return {"column": spec, "transforms": []}
    if isinstance(spec, dict):
        return {"column": spec.get("column", ""), "template": spec.get("template", ""),
                "transforms": list(spec.get("transforms", [])), "default": spec.get("default", "")}
    raise MappingError("mapping spec must be a column name or an object")


_TRANSFORMS = ("trim", "lower", "upper", "title", "strip_html", "split", "date", "number", "regex", "map",
               "default", "prefix", "suffix", "multiply", "replace")


def _check_transform(t: str):
    name = t.split(":", 1)[0]
    if name not in _TRANSFORMS:
        raise MappingError(f"unknown transform '{name}'")
    if name == "regex":
        try:
            rx = re.compile(t.split(":", 1)[1])
        except (re.error, IndexError) as exc:
            raise MappingError(f"invalid regex: {exc}") from exc
        if rx.groups > 1:
            raise MappingError("regex may have at most one capture group")
    if name == "map":
        try:
            json.loads(t.split(":", 1)[1])
        except (ValueError, IndexError) as exc:
            raise MappingError("map transform needs a JSON object, e.g. map:{\"FT\":\"full_time\"}") from exc


_REL = re.compile(r"(?i)^(\d+)\+?\s*(minute|hour|day|week|month|year)s?\s+ago$")


def parse_date(value: str, fmt: str = "auto", reference: date | None = None) -> date | None:
    v = (value or "").strip()
    if not v:
        return None
    ref = reference or date.today()
    low = v.lower()
    if low in ("today", "just posted", "just now", "new"):
        return ref
    if low == "yesterday":
        return ref - timedelta(days=1)
    m = _REL.match(v)
    if m:
        n, unit = int(m.group(1)), m.group(2).lower()
        days = {"minute": 0, "hour": 0, "day": n, "week": 7 * n, "month": 30 * n, "year": 365 * n}[unit]
        return ref - timedelta(days=days)
    if re.fullmatch(r"\d{10}(\.\d+)?|\d{13}", v):  # unix epoch seconds / millis
        ts = float(v) / (1000 if len(v) == 13 else 1)
        return datetime.fromtimestamp(ts, tz=timezone.utc).date()
    if re.fullmatch(r"\d{5}(\.\d+)?", v):  # Excel serial date
        return (datetime(1899, 12, 30) + timedelta(days=float(v))).date()
    try:
        if fmt and fmt not in ("auto", "dayfirst", "monthfirst"):
            return datetime.strptime(v, fmt).date()
        ts = pd.to_datetime(v, dayfirst=(fmt == "dayfirst"), errors="raise", utc=True)
        if pd.isna(ts):
            return None
        d = ts.date()
        return d if date(1990, 1, 1) <= d <= ref + timedelta(days=366) else None
    except (ValueError, TypeError, OverflowError):
        return None


def _apply_transforms(value, transforms: list[str], ctx: dict):
    for t in transforms:
        name, _, arg = t.partition(":")
        if isinstance(value, list) and name not in ("split",):
            value = [_apply_transforms(v, [t], ctx) for v in value]
            continue
        if name == "trim":
            value = str(value).strip()
        elif name == "lower":
            value = str(value).lower()
        elif name == "upper":
            value = str(value).upper()
        elif name == "title":
            value = str(value).title()
        elif name == "strip_html":
            value = clean_html(str(value))
        elif name == "split":
            sep = arg or ";"
            sep = "\n" if sep == "\\n" else sep
            value = [p.strip() for p in str(value).split(sep) if p.strip()]
        elif name == "regex":
            m = re.search(arg, str(value))
            value = (m.group(1) if m and m.groups() else (m.group(0) if m else ""))
        elif name == "map":
            mp = json.loads(arg)
            value = mp.get(str(value), mp.get(str(value).strip().lower(), value))
        elif name == "default":
            value = value if str(value).strip() else arg
        elif name == "prefix":
            value = f"{arg}{value}" if str(value).strip() else value
        elif name == "suffix":
            value = f"{value}{arg}" if str(value).strip() else value
        elif name == "replace":
            old, _, new = arg.partition("=>")
            value = str(value).replace(old, new)
        elif name == "multiply":
            try:
                value = str(float(str(value).replace(",", "")) * float(arg)) if str(value).strip() else value
            except ValueError:
                pass
        elif name in ("date", "number"):
            ctx.setdefault("_type_override", {})[ctx["_field"]] = (name, arg)
    return value


def _coerce(target: str, value, ctx: dict):
    meta = TARGET_FIELDS[target]
    ftype = meta["type"]
    override = ctx.get("_type_override", {}).get(target)
    if isinstance(value, list) and ftype != "list":
        value = "; ".join(value)
    if ftype == "list":
        if isinstance(value, str):
            parts = re.split(r"[;,|\n]", value) if value.strip() else []
            value = [p.strip() for p in parts if p.strip()]
        value = [str(v)[:120] for v in value][:100]
        return value, None
    value = "" if value is None else str(value).strip()
    if value == "" or value.lower() in ("nan", "none", "null", "n/a", "na", "-"):
        return ("" if ftype != "number" else None), None
    if ftype == "date" or (override and override[0] == "date"):
        fmt = override[1] if override and override[1] else ctx.get("date_format", "auto")
        d = parse_date(value, fmt, ctx.get("reference_date"))
        if d is None:
            return None, f"unparseable date '{value[:40]}'"
        return d.isoformat(), None
    if ftype == "number" or (override and override[0] == "number"):
        cleaned = re.sub(r"[^\d.\-]", "", value.replace(",", ""))
        mult = 1000 if re.search(r"\d\s*[kK]\b", value) else 1
        try:
            return float(cleaned) * mult, None
        except ValueError:
            return None, f"not a number '{value[:40]}'"
    if ftype == "url":
        if not re.match(r"^https?://[^\s]+$", value, re.I):
            return "", f"invalid URL '{value[:60]}'"
        return value[: meta.get("max", 1000)], None
    if ftype == "enum":
        if target == "employment_type":
            return normalize_employment(value), None
        if target == "remote_type":
            return normalize_remote(value), None
        if target == "seniority":
            return normalize_seniority(value), None
        return (value if value in meta["choices"] else "unknown"), None
    if ftype == "str":
        value = re.sub(r"\s+", " ", value)
        mx = meta.get("max")
        return (value[:mx] if mx else value), None
    return value, None  # text


def map_row(row: dict, column_map: dict, ctx: dict) -> tuple[dict, list[tuple[str, str]]]:
    record, issues = {}, []
    for target, spec in column_map.items():
        spec = _spec(spec)
        if spec.get("template"):
            value = re.sub(r"\{([^}]+)\}", lambda m: str(row.get(m.group(1), "")).strip(), spec["template"])
            value = re.sub(r"\s*,\s*(,\s*)+", ", ", value).strip(" ,")
        else:
            value = row.get(spec.get("column", ""), "")
        if (value is None or str(value).strip() == "") and spec.get("default"):
            value = spec["default"]
        ctx["_field"] = target
        value = _apply_transforms(value, spec.get("transforms", []), ctx)
        value, err = _coerce(target, value, ctx)
        if err:
            issues.append((target, err))
        record[target] = value
    ctx.pop("_type_override", None)
    return record, issues


def process_frame(df: pd.DataFrame, column_map: dict, required: list[str] | None = None,
                  options: dict | None = None, row_offset: int = 2):
    """Yield RowResult for every row. ``row_offset`` converts df index to file row numbers."""
    options = options or {}
    required = list(dict.fromkeys(required or DEFAULT_REQUIRED))
    ref = options.get("reference_date")
    ctx = {"date_format": options.get("date_format", "auto"),
           "reference_date": date.fromisoformat(ref) if isinstance(ref, str) and ref else None}
    for idx, row in zip(df.index, df.to_dict(orient="records")):
        rownum = int(idx) + row_offset
        record, issues = map_row(row, column_map, ctx)
        rr = RowResult(rownum, record, raw={k: str(v)[:500] for k, v in row.items()})
        issue_fields = {f for f, _ in issues}
        for f, msg in issues:
            target = rr.errors if f in required else rr.warnings
            target.append({"field": f, "code": "format" if f in required else "format_warning", "message": msg})
        for f in required:
            v = record.get(f)
            if f not in issue_fields and (v is None or v == "" or v == []):
                rr.errors.append({"field": f, "code": "missing", "message": f"mandatory field '{f}' is empty"})
        yield rr
