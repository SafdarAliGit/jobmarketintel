from __future__ import annotations

import csv
import io
import json
from pathlib import Path

import pandas as pd

MAGIC_XLSX = b"PK\x03\x04"
ENCODINGS = ("utf-8-sig", "utf-16", "cp1252", "latin-1")


class ReadError(ValueError):
    pass


def detect_kind(filename: str, head: bytes) -> str:
    ext = Path(filename).suffix.lower()
    if ext in (".xlsx", ".xlsm"):
        if not head.startswith(MAGIC_XLSX):
            raise ReadError("file has .xlsx extension but is not a valid Excel workbook")
        return "xlsx"
    if ext == ".xls":
        raise ReadError("legacy .xls is not supported; save the file as .xlsx")
    if ext in (".json", ".jsonl", ".ndjson"):
        return "json"
    if ext in (".csv", ".tsv", ".txt"):
        if head.startswith(MAGIC_XLSX) or b"\x00\x00" in head[:64] and not head.startswith((b"\xff\xfe", b"\xfe\xff")):
            raise ReadError("file content does not look like text/CSV")
        return "csv"
    raise ReadError(f"unsupported file type '{ext}' (use CSV, JSON or XLSX)")


def _decode(raw: bytes, encoding: str | None) -> tuple[str, str]:
    if encoding and encoding != "auto":
        return raw.decode(encoding), encoding
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16"), "utf-16"
    for enc in ENCODINGS:
        if enc == "utf-16":
            continue
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    raise ReadError("could not detect text encoding")


def _get_path(obj, path: str):
    if not path or path in ("$", "."):
        return obj
    for part in path.lstrip("$.").split("."):
        if part == "":
            continue
        if isinstance(obj, list):
            obj = obj[int(part)]
        elif isinstance(obj, dict):
            if part not in obj:
                raise ReadError(f"JSON path segment '{part}' not found")
            obj = obj[part]
        else:
            raise ReadError(f"JSON path segment '{part}' not applicable")
    return obj


def _flatten(rec: dict, prefix: str = "", out: dict | None = None, depth: int = 0) -> dict:
    out = {} if out is None else out
    for k, v in rec.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict) and depth < 3:
            _flatten(v, key + ".", out, depth + 1)
        elif isinstance(v, list):
            if all(not isinstance(x, (dict, list)) for x in v):
                out[key] = "; ".join("" if x is None else str(x) for x in v)
            else:
                out[key] = json.dumps(v, ensure_ascii=False)
        else:
            out[key] = "" if v is None else str(v)
    return out


def _find_records(data):
    if isinstance(data, list):
        return data, "$"
    if isinstance(data, dict):
        for k, v in data.items():
            if isinstance(v, list) and v and isinstance(v[0], dict):
                return v, f"$.{k}"
        for k, v in data.items():
            if isinstance(v, dict):
                for k2, v2 in v.items():
                    if isinstance(v2, list) and v2 and isinstance(v2[0], dict):
                        return v2, f"$.{k}.{k2}"
    raise ReadError("could not find a list of records in the JSON file; set the records path")


def read_file(path: str | Path, kind: str, options: dict | None = None, nrows: int | None = None) -> tuple[pd.DataFrame, dict]:
    """Read into a DataFrame of strings. Returns (df, info) where info has detected options."""
    options = options or {}
    path = Path(path)
    info: dict = {"kind": kind}
    if kind == "xlsx":
        sheet = options.get("sheet")
        try:
            xl = pd.ExcelFile(path, engine="openpyxl")
        except Exception as exc:  # noqa: BLE001
            raise ReadError(f"cannot open workbook: {exc}") from exc
        info["sheets"] = xl.sheet_names
        sheet = sheet if sheet in xl.sheet_names else xl.sheet_names[0]
        header_row = int(options.get("header_row", 0))
        df = xl.parse(sheet, dtype=str, header=header_row, nrows=nrows, keep_default_na=False)
        info["sheet"] = sheet
    elif kind == "csv":
        raw = path.read_bytes()
        text, enc = _decode(raw, options.get("encoding"))
        info["encoding"] = enc
        delim = options.get("delimiter")
        if not delim or delim == "auto":
            sample = text[:20000]
            try:
                delim = csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
            except csv.Error:
                delim = ","
        elif delim == "\\t":
            delim = "\t"
        info["delimiter"] = delim
        try:
            df = pd.read_csv(io.StringIO(text), sep=delim, dtype=str, keep_default_na=False, nrows=nrows,
                             skiprows=int(options.get("skip_rows", 0)), on_bad_lines="error", engine="python")
        except Exception as exc:  # noqa: BLE001
            raise ReadError(f"CSV parse error: {exc}") from exc
    elif kind == "json":
        raw = path.read_bytes()
        text, enc = _decode(raw, options.get("encoding"))
        stripped = text.lstrip()
        records = None
        if not stripped.startswith(("[", "{")) or (path.suffix.lower() in (".jsonl", ".ndjson")):
            records = [json.loads(line) for line in text.splitlines() if line.strip()]
            info["records_path"] = "jsonl"
        else:
            try:
                data = json.loads(text)
            except ValueError:
                try:
                    records = [json.loads(line) for line in text.splitlines() if line.strip()]
                    info["records_path"] = "jsonl"
                except ValueError as exc:
                    raise ReadError(f"invalid JSON: {exc}") from exc
            if records is None:
                rp = options.get("records_path")
                if rp:
                    records = _get_path(data, rp)
                    info["records_path"] = rp
                else:
                    records, info["records_path"] = _find_records(data)
        if not isinstance(records, list):
            raise ReadError("records path does not point to a list")
        if nrows:
            records = records[:nrows]
        rows = [_flatten(r) if isinstance(r, dict) else {"value": str(r)} for r in records]
        df = pd.DataFrame(rows, dtype=str).fillna("")
    else:
        raise ReadError(f"unknown kind {kind}")
    df.columns = [str(c).strip() for c in df.columns]
    if len(set(df.columns)) != len(df.columns):
        seen, cols = {}, []
        for c in df.columns:
            seen[c] = seen.get(c, 0) + 1
            cols.append(c if seen[c] == 1 else f"{c}_{seen[c]}")
        df.columns = cols
    df = df.fillna("").astype(str)
    df = df[~(df.apply(lambda r: "".join(r).strip() == "", axis=1))] if len(df) else df
    info["columns"] = list(df.columns)
    return df, info
