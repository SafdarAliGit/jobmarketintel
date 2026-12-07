import json
import os

import openpyxl
import pytest

from data_import.dedupe import dedupe_hash
from data_import.mapping import parse_date, process_frame, suggest_mapping, validate_mapping
from data_import.normalize import normalize_company, resolve_location
from data_import.readers import ReadError, detect_kind, read_file

from ..conftest import FIXTURES


def test_detect_kind():
    assert detect_kind("a.csv", b"title,company") == "csv"
    assert detect_kind("a.xlsx", b"PK\x03\x04....") == "xlsx"
    with pytest.raises(ReadError):
        detect_kind("a.xlsx", b"not a zip")
    with pytest.raises(ReadError):
        detect_kind("a.exe", b"MZ")


def test_csv_semicolon_and_suggest():
    df, info = read_file(os.path.join(FIXTURES, "jobs_semicolon.csv"), "csv")
    assert info["delimiter"] == ";"
    assert len(df) == 7
    m = suggest_mapping(info["columns"])
    assert m["title"] == "Job Title" and m["company"] == "Employer" and m["posted_at"] == "Date Posted"
    assert m["description"] == "Details" and m["skills_raw"] == "Tags" and m["salary_raw"] == "Pay"


def test_csv_cp1252(tmp_path):
    p = tmp_path / "x.csv"
    p.write_bytes("title,company\nIngénieur données,Société Générale\n".encode("cp1252"))
    df, info = read_file(p, "csv")
    assert info["encoding"] == "cp1252" and df.iloc[0]["title"] == "Ingénieur données"


def test_json_nested_autodetect():
    df, info = read_file(os.path.join(FIXTURES, "jobs_nested.json"), "json")
    assert info["records_path"] == "$.data.jobs"
    assert "company.name" in df.columns and df.iloc[0]["skills"] == "Spark; dbt"


def test_jsonl(tmp_path):
    p = tmp_path / "x.jsonl"
    p.write_text("\n".join(json.dumps({"title": f"t{i}"}) for i in range(3)))
    df, info = read_file(p, "json")
    assert len(df) == 3


def test_xlsx(tmp_path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Position", "Company", "Posted"])
    ws.append(["Cloud Architect", "Theta", "2025-01-15"])
    p = tmp_path / "x.xlsx"
    wb.save(p)
    df, info = read_file(p, "xlsx")
    assert df.iloc[0]["Position"] == "Cloud Architect" and info["sheet"] == "Sheet"


def test_mapping_validation_and_rows():
    df, info = read_file(os.path.join(FIXTURES, "jobs_semicolon.csv"), "csv")
    cmap = {"title": "Job Title", "company": "Employer", "city": "City", "country": "Country",
            "posted_at": "Date Posted", "description": "Details", "skills_raw": {"column": "Tags", "transforms": ["split:,"]},
            "salary_raw": "Pay"}
    assert validate_mapping(cmap, info["columns"], ["title"]) == []
    assert validate_mapping({"title": "Nope"}, info["columns"], ["title"])
    rows = list(process_frame(df, cmap, ["title"]))
    assert rows[0].ok and rows[0].record["skills_raw"] == ["MLOps", "Kubernetes"]
    assert not rows[4].ok and rows[4].errors[0]["code"] == "missing"
    assert rows[5].ok and rows[5].warnings and rows[5].record["posted_at"] is None  # bad date is a warning
    assert rows[0].row_number == 2


def test_required_date_error():
    import pandas as pd
    df = pd.DataFrame([{"t": "x", "d": "garbage"}])
    rows = list(process_frame(df, {"title": "t", "posted_at": "d"}, ["title", "posted_at"]))
    assert not rows[0].ok and rows[0].errors[0]["code"] == "format"


def test_transforms():
    import pandas as pd
    df = pd.DataFrame([{"t": " <b>Data Engineer</b> ", "typ": "FT", "s": "80", "id": "REF-123"}])
    cmap = {"title": {"column": "t", "transforms": ["strip_html", "trim"]},
            "employment_type": {"column": "typ", "transforms": ['map:{"FT": "full time"}']},
            "salary_min": {"column": "s", "transforms": ["multiply:1000"]},
            "external_id": {"column": "id", "transforms": ["regex:REF-(\\d+)"]},
            "source_name": {"template": "Board {id}"}}
    r = list(process_frame(df, cmap, ["title"]))[0].record
    assert r["title"] == "Data Engineer" and r["employment_type"] == "full_time"
    assert r["salary_min"] == 80000 and r["external_id"] == "123" and r["source_name"] == "Board REF-123"


def test_dates():
    from datetime import date
    ref = date(2025, 6, 10)
    assert parse_date("3 days ago", reference=ref) == date(2025, 6, 7)
    assert parse_date("02/03/2025", "dayfirst") == date(2025, 3, 2)
    assert parse_date("45658") == date(2025, 1, 1)
    assert parse_date("1735689600") == date(2025, 1, 1)
    assert parse_date("not a date") is None


def test_normalization_and_dedupe():
    assert normalize_company("Acme Analytics GmbH") == normalize_company("ACME Analytics")
    loc = resolve_location({"city": "Berlin", "country": "Deutschland"})
    assert loc["country_code"] == "DE"
    h1 = dedupe_hash("ML Engineer", "acme", "berlin|de", "2025-01-01")
    assert h1 == dedupe_hash("ml  engineer", "ACME", "Berlin|DE", "2025-01-01")
    assert h1 != dedupe_hash("ML Engineer", "acme", "berlin|de", "2025-01-02")
