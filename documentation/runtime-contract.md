# Runtime Contract (Django project ⇄ Control Board ⇄ Installer)

The three projects are independent code bases that never import each other:

| Project | Location (workspace) | Python package | Role |
|---|---|---|---|
| Django project | `jobmarketintel/` | `backend`, `ai_engine`, `data_import`, `scraping`, `database`, `jmi_shared` | the application |
| Control Board | `jmi_desktop_control/` | `jmi_control` | supervises the application's processes |
| Installer | `jmi_installer/` | `jmi_installer` | installs/upgrades/uninstalls both |

They cooperate only through this contract. Each project carries its own implementation of the path rules
(`jmi_shared/paths.py`, `jmi_control/contract.py`, `jmi_installer/contract.py`); a test in the Control Board compares
its layout with the project's when `JMI_PROJECT_DIR` is set.

## Directories
| | `JMI_HOME` set (portable/dev) | Windows | Linux |
|---|---|---|---|
| root | `$JMI_HOME` | `%LOCALAPPDATA%\JobMarketIntel` | `~/.local/share/jobmarketintel` |
| data | `root/data` | `root\data` | `root/data` |
| config | `root/config` | `%APPDATA%\JobMarketIntel` | `~/.config/jobmarketintel` |
| logs / run | `root/logs`, `root/run` | `root\logs`, `root\run` | `~/.local/state/jobmarketintel/{logs,run}` |

## Files
| File | Written by | Read by | Content |
|---|---|---|---|
| `config/config.toml` | installer, Control Board settings | all | ports, database engine, frontend dist dir, `runtime.python` (project interpreter), `runtime.app_dir` (dir containing `backend/`), `runtime.project_dir` (source checkout, dev only), desktop options |
| `config/secret.key` | project / Control Board (first use) | project, Control Board | Fernet key for stored credentials |
| `config/django.key` | project | project | Django `SECRET_KEY` |
| `data/jmi.sqlite3` | project | project; Control Board & installer (backup/integrity) | database |
| `data/backups/jmi-backup-*.zip` | all three | all three | `jmi.sqlite3` + `manifest.json` (sha256, counts, migrations) |
| `run/state.json` | Control Board | Control Board | `{service: {pid, create_time, started_at}}` |
| `run/<svc>.heartbeat` | project worker/collector | Control Board | `"<pid> <unix time> <task id>"` |
| `run/<svc>.stop` | Control Board | project worker/collector | graceful stop request |
| `run/netpolicy.json` | project (on settings change) | project, Control Board | online mode + feature flags |
| `install.json` (root) | installer | Control Board, installer | versions, `installer_cmd`, shortcuts, pre-upgrade backup, history |

## Commands (run with `runtime.python`, cwd = `runtime.app_dir`)
| Service | Command | Health |
|---|---|---|
| NLP engine | `python -m ai_engine.server --port <nlp_port>` | `GET /health` → JSON with `"engine_version"` |
| Web | `python -m waitress --listen=127.0.0.1:<web_port> backend.config.wsgi:application` | `GET /api/v1/health` → `"db": true` |
| Worker / collector | `python -m backend.manage run_worker` / `run_collector` | heartbeat < 30 s |
| Maintenance | `python -m backend.manage migrate | seed_reference | create_admin --username U` (`JMI_ADMIN_PASSWORD`) | exit code |

Environment passed to children: `PYTHONPATH=<app_dir>`, `DJANGO_SETTINGS_MODULE=backend.config.settings.prod`,
`JMI_SUPERVISED=1` (log to files only), `JMI_HOME` (portable installs), `JMI_DB_PATH` (installer: migrate a copy).

## Installed layout (installer)
```
<root>/runtime/python/        bundled CPython 3.12
<root>/venvs/<version>/       Django project environment (one per version, previous kept for rollback)
<root>/app/<version>/frontend built web UI
<root>/control/venv/          Control Board + installer environment (independent of project upgrades)
<root>/bin/jmi-control        launcher → control venv: python -m jmi_control
<root>/install.json
```
