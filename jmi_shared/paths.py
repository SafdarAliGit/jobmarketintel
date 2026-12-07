"""Filesystem layout.

All locations derive from platformdirs unless ``JMI_HOME`` is set, in which case
everything lives under that single directory (portable/dev/test mode).
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import platformdirs

from .version import APP_NAME

REPO_ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class AppPaths:
    root: Path        # install root (program, runtime, venvs)
    data: Path        # database, uploads, reports, backups
    config: Path      # config.toml, secret keys
    logs: Path
    run: Path         # pid/state/heartbeat files

    @property
    def db_file(self) -> Path:
        return self.data / "jmi.sqlite3"

    @property
    def uploads(self) -> Path:
        return self.data / "uploads"

    @property
    def reports(self) -> Path:
        return self.data / "reports"

    @property
    def backups(self) -> Path:
        return self.data / "backups"

    @property
    def models(self) -> Path:
        return self.data / "models"

    @property
    def config_file(self) -> Path:
        return self.config / "config.toml"

    @property
    def state_file(self) -> Path:
        return self.run / "state.json"

    @property
    def netpolicy_file(self) -> Path:
        return self.run / "netpolicy.json"

    def ensure(self) -> "AppPaths":
        for p in (self.root, self.data, self.config, self.logs, self.run,
                  self.uploads, self.reports, self.backups, self.models):
            p.mkdir(parents=True, exist_ok=True)
        return self


def get_paths() -> AppPaths:
    home = os.environ.get("JMI_HOME")
    if home:
        h = Path(home).expanduser().resolve()
        return AppPaths(root=h, data=h / "data", config=h / "config", logs=h / "logs", run=h / "run")
    if os.name == "nt":
        local = Path(platformdirs.user_data_dir(APP_NAME, appauthor=False, roaming=False))
        roaming = Path(platformdirs.user_config_dir(APP_NAME, appauthor=False, roaming=True))
        return AppPaths(root=local, data=local / "data", config=roaming,
                        logs=local / "logs", run=local / "run")
    slug = APP_NAME.lower()
    data_home = Path(platformdirs.user_data_dir(slug, appauthor=False))
    return AppPaths(
        root=data_home,
        data=data_home / "data",
        config=Path(platformdirs.user_config_dir(slug, appauthor=False)),
        logs=Path(platformdirs.user_state_dir(slug, appauthor=False)) / "logs",
        run=Path(platformdirs.user_state_dir(slug, appauthor=False)) / "run",
    )
