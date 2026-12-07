"""config.toml — machine-level configuration readable without Django."""
from __future__ import annotations

import copy
import os
import sys
import tomllib
from pathlib import Path
from typing import Any

import tomli_w

from .paths import REPO_ROOT, get_paths

DEFAULTS: dict[str, Any] = {
    "server": {"host": "127.0.0.1", "web_port": 8740, "nlp_port": 8741, "allow_lan": False},
    "database": {
        "engine": "sqlite",  # sqlite | postgresql
        "pg_host": "127.0.0.1", "pg_port": 5432, "pg_name": "jmi", "pg_user": "jmi",
        "pg_password_encrypted": "",
    },
    "frontend": {"serve": True, "dist_dir": "", "dev_mode": False, "dev_port": 5173},
    "nlp": {"mode": "service", "spacy_model": "en_core_web_sm"},  # service | inprocess
    "runtime": {"python": "", "app_dir": "", "project_dir": ""},  # written by the installer; read by the Control Board
}


def _merge(base: dict, override: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def load_config(path: Path | None = None) -> dict[str, Any]:
    path = path or get_paths().config_file
    data: dict[str, Any] = {}
    if path.exists():
        with open(path, "rb") as fh:
            data = tomllib.load(fh)
    return _merge(DEFAULTS, data)


def save_config(cfg: dict[str, Any], path: Path | None = None) -> Path:
    path = path or get_paths().config_file
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with open(tmp, "wb") as fh:
        tomli_w.dump(cfg, fh)
    os.replace(tmp, path)
    return path


def update_config(changes: dict[str, Any], path: Path | None = None) -> dict[str, Any]:
    cfg = _merge(load_config(path), changes)
    save_config(cfg, path)
    return cfg


def python_executable(cfg: dict | None = None) -> str:
    cfg = cfg or load_config()
    return cfg["runtime"].get("python") or sys.executable


def app_dir(cfg: dict | None = None) -> Path:
    cfg = cfg or load_config()
    return Path(cfg["runtime"].get("app_dir") or REPO_ROOT)


def frontend_dist(cfg: dict | None = None) -> Path:
    cfg = cfg or load_config()
    d = cfg["frontend"].get("dist_dir") or os.environ.get("JMI_FRONTEND_DIST")
    return Path(d) if d else REPO_ROOT / "frontend" / "dist"
