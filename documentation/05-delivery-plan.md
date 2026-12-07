# 05 — Delivery Plan, Testing Gates and Acceptance Mapping

Each phase ends with a **gate**: its automated tests pass and a short demo checklist is met before the next phase starts.

| Phase | Scope | Gate (must pass) |
|---|---|---|
| 1 | Architecture, ERD, structure, wireframes | Reviewed and approved by you |
| 2 | Django backend + DB: `jmi_shared`, all models and migrations, auth/RBAC, AppSettings, audit log, task queue, health, FTS5, backup/restore/integrity scripts | pytest: models, constraints, RBAC matrix, API auth, migrations on SQLite **and** PostgreSQL (docker), offline socket guard |
| 3 | React frontend: shell, auth, all pages wired to the real API, empty states, built static served by Django | Vitest components; Playwright smoke against `vite build` output; no Node at runtime |
| 4 | File import engine: readers, mapping UI, validation, dedupe, history, error report | Fixture files *I create to test edge cases* (encodings, bad dates, duplicates); then **your real file** gets a saved mapping preset |
| 5 | AI/NLP engine: extractors, taxonomy, classification, trends, emerging tech, correlation, NLP service | Unit tests per extractor; `nlp_eval` run on your validated sample; target precision ≥ 0.80 |
| 6 | Online: provider adapters (AI and search), validation pass, rate limiting, robots.txt, scheduler | Adapter tests with recorded/mock HTTP; proof that nothing leaves the machine while offline |
| 7 | Analytics and reports: dashboards, skill gap, salary/experience, location, PDF/CSV | Numbers in UI = SQL ground truth (tests compute both); PDF renders offline |
| 8 | Desktop Control Board | pytest-qt: start/stop/restart, re-attach, crash restart, broken-Django scenario, close dialog |
| 9 | Installers: Linux AppImage + DEB (built here), Windows EXE (built on Windows/CI) | Clean VM install with network disabled, upgrade with rollback, uninstall keep/delete |
| 10 | Integration and acceptance | Full acceptance checklist below |

## Acceptance criteria → verification

| Criterion | How it is verified |
|---|---|
| Windows and Linux installers work | Clean-VM install tests (Windows 10, Windows 11, Ubuntu 22.04/24.04, Debian 12) |
| Automatic runtime and dependency install | Test VMs with no Python installed |
| Automatic venv and SQLite initialisation | Installer test asserts venv, DB file, migrations applied, admin exists |
| No terminal operations | Manual script: install → use → backup → upgrade → uninstall using only GUIs |
| Complete offline functionality | `tests/offline` + VM with network adapter disabled |
| Configurable online AI/search | Settings validation tests; adapter tests |
| Working structured file import | Your file imports with its saved preset; error report correct |
| Functional desktop service controls | pytest-qt suite + manual checklist |
| Backup and restore | Round-trip test: checksum, row counts, app starts on restored DB |
| Data-safe upgrades and uninstall | Upgrade from N-1 with populated DB; forced migration failure ⇒ rollback leaves data intact |
| ≥ 1,000 real job records | Loaded from **your** data/providers; count shown on dashboard (never synthesised) |
| ≥ 80% skill extraction precision | `nlp_eval` report on a human-validated sample of your records |
| Top 10 skills per target category | Dashboard + report for AI, ML, Data Science, Cloud, computed from imported data |

## Risks

| Risk | Mitigation |
|---|---|
| Installer size (PySide6 + spaCy + scipy ≈ 600–900 MB) | Offer a "full offline" and a "web-install" variant; strip unused Qt modules |
| Windows Defender/SmartScreen flags unsigned EXE | Code-signing certificate (you need to provide one); documented in admin guide |
| SQLite write contention (web + worker) | WAL mode, short transactions, `busy_timeout=5000`, worker batches commits |
| Skill ambiguity (Go, R, C, Spark, Rust…) | Case-sensitive aliases + context rules + evaluation feedback loop |
| Provider ToS changes | Adapters are disabled by default; per-provider terms notes; API-first collection |
