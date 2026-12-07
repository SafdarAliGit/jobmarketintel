# 06 — Acceptance Status (as built, 2026-12-06)

> The Control Board and the installer now live in the independent sibling projects `../jmi_desktop_control` and
> `../jmi_installer`; the tests referenced for them below live there.

Verified on Debian 13 (x86_64, Python 3.12.15). "Verified" means an automated test or a recorded run, not just an inspection.

| Criterion | Status | Evidence / what remains |
|---|---|---|
| Linux installers work | **Verified (payload, wizard, .deb)** | `jmi_installer: pytest --run-installer` (6 tests): offline install in a network-less namespace, health, login, upgrade, failed-upgrade rollback, rollback, uninstall. `.deb` built with dpkg-deb. AppImage: AppDir prepared; the final `appimagetool` step was not run here (it downloads and executes a third-party binary — run `jmi_installer/build/build_linux.sh` yourself). |
| Windows installer works | **Built only on Windows** | `jmi_installer/build/build_windows.ps1` + `jmi_setup.iss` + CI job. Windows dependency lock resolves (81 packages, all wheels). Not executed: no Windows machine here. |
| Automatic runtime + dependency installation | **Verified (Linux)** | Bundled CPython 3.12 + 82-wheel offline wheelhouse; `pip --no-index`. |
| Automatic venv + SQLite initialisation | **Verified** | Installer test asserts venv, DB, migrations, admin. |
| No terminal for normal users | **Implemented** | GUI wizard, Control Board, web UI. |
| Complete offline functionality | **Verified** | `tests/offline` (strict socket guard: import → NLP → analytics → PDF/CSV); install in network-less namespace. |
| Configurable online AI/search | **Verified** | Validation gate tests; adapters for Adzuna, USAJOBS, Remotive, Arbeitnow, generic JSON, HTML (BS4), Selenium, Scrapy spider; Ollama / OpenAI-compatible / Anthropic providers. Remotive and Arbeitnow parsed live (1 request each). |
| Structured file import | **Verified with test fixtures** | CSV/JSON/XLSX, mapping, transforms, validation, dedupe, history, error CSV. Your real file still needs a saved mapping preset once you provide it. |
| Desktop service controls | **Verified** | `jmi_desktop_control` tests (supervisor: start/stop, health identity check, re-attach, PID-reuse guard, crash restart, give-up, port conflict; GUI smoke; no Django import). Exercised against the real services. |
| Backup and restore | **Verified** | Round-trip + corrupt-backup tests; restore UI in Control Board. |
| Data-safe upgrades and uninstall | **Verified (Linux)** | Migration on a copy + integrity check + swap; forced failure keeps old version and data. |
| ≥ 1,000 real job records | **Pending your data** | The system never generates jobs. Import your file, or enable online mode with a provider (Remotive/Arbeitnow need no key). |
| ≥ 80 % skill-extraction precision | **Pending validated data** | Developer regression set (25 hand-written snippets): P = 0.99, R = 0.98 — this set was written by the developer and is **not** an independent validation. Measure on 200–300 of your real jobs via Administration → NLP & evaluation or `tests/nlp_eval/evaluate.py`. |
| Top 10 skills per target category | **Implemented + tested** | Dashboard, `/analytics/top-skills-by-category`, PDF/CSV report; values are SQL-verified in tests. |
| PostgreSQL (optional) | **Implemented, not tested here** | Settings, migrations and FTS fallback written; no PostgreSQL server was available for a test run. |

## Test inventory
- Django project: unit, API/RBAC, import flow, analytics ground-truth, reports, online gate, task queue, backups, offline E2E, NLP dev set — `pytest` (104). Control Board project: 12. Installer project: 6 unit + 6 integration.
- Frontend: Vitest (7). Browser E2E: Playwright (14) against a live installation (login → import wizard → all pages, light/dark, zero console errors/CSP violations).
- Installer: 6 integration tests (`jmi_installer: pytest --run-installer`).
