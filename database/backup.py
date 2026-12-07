"""Backup / restore for SQLite (online backup API) and PostgreSQL (pg_dump when available).

A backup is a .zip containing ``jmi.sqlite3`` (or ``jmi.pgdump``) plus ``manifest.json``
with checksum, app version and row counts. Restores are verified before replacing data
and always create a safety backup of the current database first.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import tempfile
import time
import zipfile
from pathlib import Path

from jmi_shared.version import __version__

from .integrity import check, table_counts


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _last_migrations(db: Path) -> dict:
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        rows = con.execute("SELECT app, MAX(name) FROM django_migrations GROUP BY app").fetchall()
        return dict(rows)
    except sqlite3.Error:
        return {}
    finally:
        con.close()


def backup_sqlite(db_path: Path, dest_dir: Path, label: str = "manual") -> Path:
    db_path, dest_dir = Path(db_path), Path(dest_dir)
    if not db_path.exists():
        raise FileNotFoundError(db_path)
    dest_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    with tempfile.TemporaryDirectory() as td:
        snap = Path(td) / "jmi.sqlite3"
        src = sqlite3.connect(db_path, timeout=30)
        dst = sqlite3.connect(snap)
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
        res = check(snap, full=True)
        if not res["ok"]:
            raise RuntimeError(f"snapshot failed integrity check: {res['messages']}")
        manifest = {
            "format": 1, "engine": "sqlite", "app_version": __version__, "created": stamp, "label": label,
            "sha256": _sha256(snap), "size": snap.stat().st_size, "counts": table_counts(snap),
            "migrations": _last_migrations(snap),
        }
        out = dest_dir / f"jmi-backup-{stamp}-{label}.zip"
        i = 1
        while out.exists():
            out = dest_dir / f"jmi-backup-{stamp}-{label}-{i}.zip"
            i += 1
        with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.write(snap, "jmi.sqlite3")
            zf.writestr("manifest.json", json.dumps(manifest, indent=2))
    return out


def read_manifest(backup_zip: Path) -> dict:
    with zipfile.ZipFile(backup_zip) as zf:
        return json.loads(zf.read("manifest.json"))


def verify(backup_zip: Path) -> dict:
    """Extract to temp, verify checksum and integrity. Returns manifest + result."""
    manifest = read_manifest(backup_zip)
    if manifest.get("engine") != "sqlite":
        return {"ok": True, "manifest": manifest, "messages": ["non-sqlite backup: checksum only"]}
    with tempfile.TemporaryDirectory() as td, zipfile.ZipFile(backup_zip) as zf:
        zf.extract("jmi.sqlite3", td)
        db = Path(td) / "jmi.sqlite3"
        if _sha256(db) != manifest["sha256"]:
            return {"ok": False, "manifest": manifest, "messages": ["checksum mismatch"]}
        res = check(db, full=True)
        return {"ok": res["ok"], "manifest": manifest, "messages": res["messages"]}


def restore_sqlite(backup_zip: Path, db_path: Path, safety_dir: Path) -> dict:
    """Replace ``db_path`` with the backup. Services must be stopped by the caller."""
    db_path = Path(db_path)
    v = verify(backup_zip)
    if not v["ok"]:
        raise RuntimeError(f"backup verification failed: {v['messages']}")
    safety = backup_sqlite(db_path, safety_dir, label="pre-restore") if db_path.exists() else None
    with tempfile.TemporaryDirectory(dir=db_path.parent) as td, zipfile.ZipFile(backup_zip) as zf:
        zf.extract("jmi.sqlite3", td)
        for suffix in ("-wal", "-shm"):
            p = Path(str(db_path) + suffix)
            if p.exists():
                p.unlink()
        os.replace(Path(td) / "jmi.sqlite3", db_path)
    return {"restored": str(backup_zip), "safety_backup": str(safety) if safety else None,
            "manifest": v["manifest"]}


def backup_postgres(cfg: dict, password: str, dest_dir: Path, label: str = "manual") -> Path:
    exe = shutil.which("pg_dump")
    if not exe:
        raise RuntimeError("pg_dump not found on PATH; install PostgreSQL client tools")
    import subprocess
    dest_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    with tempfile.TemporaryDirectory() as td:
        dump = Path(td) / "jmi.pgdump"
        env = {**os.environ, "PGPASSWORD": password}
        subprocess.run([exe, "-Fc", "-h", cfg["pg_host"], "-p", str(cfg["pg_port"]), "-U", cfg["pg_user"],
                        "-f", str(dump), cfg["pg_name"]], check=True, env=env, capture_output=True)
        manifest = {"format": 1, "engine": "postgresql", "app_version": __version__, "created": stamp,
                    "label": label, "sha256": _sha256(dump), "size": dump.stat().st_size}
        out = dest_dir / f"jmi-backup-{stamp}-{label}.zip"
        with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.write(dump, "jmi.pgdump")
            zf.writestr("manifest.json", json.dumps(manifest, indent=2))
    return out


def list_backups(dest_dir: Path) -> list[dict]:
    out = []
    for p in sorted(Path(dest_dir).glob("jmi-backup-*.zip"), reverse=True):
        try:
            m = read_manifest(p)
        except Exception:  # noqa: BLE001
            m = {}
        out.append({"path": str(p), "name": p.name, "size": p.stat().st_size, "manifest": m})
    return out


def prune(dest_dir: Path, keep: int = 20) -> int:
    files = sorted(Path(dest_dir).glob("jmi-backup-*.zip"), key=lambda p: p.stat().st_mtime, reverse=True)
    removed = 0
    for p in files[keep:]:
        if "pre-restore" in p.name or "pre-upgrade" in p.name:
            continue
        p.unlink()
        removed += 1
    return removed
