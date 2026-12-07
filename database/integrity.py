"""SQLite integrity checks (works even if Django is broken)."""
from __future__ import annotations

import sqlite3
from pathlib import Path


def check(db_path: Path, full: bool = False) -> dict:
    if not Path(db_path).exists():
        return {"ok": False, "messages": ["database file does not exist"], "size": 0}
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=10)
    try:
        rows = con.execute("PRAGMA integrity_check" if full else "PRAGMA quick_check").fetchall()
        fk = con.execute("PRAGMA foreign_key_check").fetchall()
        msgs = [r[0] for r in rows]
        ok = msgs == ["ok"] and not fk
        if fk:
            msgs.append(f"{len(fk)} foreign key violation(s)")
        return {"ok": ok, "messages": msgs, "size": Path(db_path).stat().st_size}
    finally:
        con.close()


def vacuum(db_path: Path) -> None:
    con = sqlite3.connect(db_path, timeout=30)
    try:
        con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        con.execute("VACUUM")
    finally:
        con.close()


def table_counts(db_path: Path, tables=("jobs_job", "jobs_skill", "jobs_jobskill", "accounts_user")) -> dict:
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=10)
    try:
        out = {}
        for t in tables:
            try:
                out[t] = con.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]  # noqa: S608 - fixed names
            except sqlite3.Error:
                out[t] = None
        return out
    finally:
        con.close()
