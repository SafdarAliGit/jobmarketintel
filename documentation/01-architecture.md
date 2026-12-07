# 01 — System Architecture

**Product:** AI Job Market Intelligence System (JMI)
**Targets:** Windows 10/11 (x64), Linux (x86_64, glibc ≥ 2.31)
**Status:** Phase 1 — architecture baseline (v0.1)

---

## 1. Guiding principles

| # | Principle | Consequence in the design |
|---|-----------|---------------------------|
| P1 | **Offline-first** | Every core feature (import → NLP → analytics → reports) runs with no network. Online features are opt-in plugins behind one network gate. |
| P2 | **No fabricated data** | No seed jobs, no sample salaries, no hardcoded charts. Empty database ⇒ empty states that tell the user to import data. Statistics are always computed from stored records and show their sample size (`n`). |
| P3 | **No terminal for end users** | Installer wizard and Control Board do everything; CLI exists only for developers. |
| P4 | **Supervisor independent of the app** | The PySide6 Control Board never imports Django; it still works when the backend is broken. |
| P5 | **Per-user, no-admin install** | Installs into the user profile by default. No system services, no admin prompt (system-wide DEB is optional). |
| P6 | **Single source of truth** | One SQLite file (or PostgreSQL DB) via Django ORM. Every module that writes data goes through Django models or the API. |

---

## 2. Runtime topology

```
 ┌────────────────────────────────────────── User machine ───────────────────────────────────────────┐
 │                                                                                                    │
 │   ┌─────────────────────────┐   spawns / monitors (PID + create_time, health URLs)                │
 │   │  Desktop Control Board  │──────────────┬────────────────┬──────────────────┬───────────────┐  │
 │   │  (PySide6, own process) │              │                │                  │               │  │
 │   └───────────┬─────────────┘              ▼                ▼                  ▼               ▼  │
 │               │ opens browser   ┌──────────────────┐ ┌──────────────┐ ┌─────────────────┐ ┌──────────┐│
 │               └────────────────▶│ Web service      │ │ Worker       │ │ NLP engine      │ │ Scraper  ││
 │                                 │ waitress + Django│ │ manage.py    │ │ ai_engine.server│ │ (online  ││
 │   Browser ── http://127.0.0.1 ─▶│ :8740            │ │ run_worker   │ │ :8741 (loopback)│ │  only)   ││
 │   (React SPA)                   │  /api/v1 (Ninja) │ │ DB task queue│ │ spaCy/sklearn   │ │ adapters ││
 │                                 │  /  (SPA static) │ │ scheduler    │ │ optional Ollama │ │ Scrapy   ││
 │                                 └───────┬──────────┘ └──────┬───────┘ └────────┬────────┘ └────┬─────┘│
 │                                         │ Django ORM        │                  │ HTTP(loopback)  │      │
 │                                         ▼                   ▼                  │                 ▼      │
 │                                 ┌───────────────────────────────────┐          │       NetGuard ──▶ Internet
 │                                 │ SQLite  data/jmi.sqlite3 (WAL)    │◀─────────┘       (blocked unless
 │                                 │ or PostgreSQL (optional)          │                   Online Mode ON)
 │                                 └───────────────────────────────────┘                                 │
 │   Ollama (optional, external process, http://127.0.0.1:11434) ◀── used by NLP engine if configured    │
 └────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

### 2.1 Processes and what the Control Board can do with them

| Service | Process | Port | Start/Stop | Health check | Notes |
|---|---|---|---|---|---|
| **Backend (web)** | `waitress-serve` hosting `backend.config.wsgi` | 8740 (configurable, loopback) | yes | `GET /api/v1/health` | Serves REST API **and** built React files (WhiteNoise). |
| **Frontend** | *production:* part of web service · *dev mode:* `vite` | 5173 (dev only) | prod: enable/disable SPA serving · dev: start/stop Vite | `GET /` returns `index.html` | Node.js is **never** needed on end-user systems. |
| **AI/NLP engine** | `python -m ai_engine.server` | 8741 (loopback) | yes | `GET /health` (reports loaded models) | Loads spaCy model once; keeps web/worker light. |
| **Background worker** | `manage.py run_worker` | — | yes | heartbeat row in `worker_heartbeat` (< 30 s old) | Imports, NLP batches, trend snapshots, reports, scheduled searches. |
| **Job scraper** | `manage.py run_collector` | — | only when Online Mode **and** Scraping are ON | heartbeat row | Control is greyed out with reason when offline. |
| **Database** | SQLite: in-process · PostgreSQL: external | 5432 (PG) | SQLite: n/a · PG: start/stop only if a locally-managed instance is configured | `PRAGMA quick_check` / `SELECT 1` | Backup, restore, integrity check, vacuum. |
| **Ollama** (optional) | `ollama serve` | 11434 | start if installed & not running | `GET /api/tags` | Never auto-downloads models offline. |

### 2.2 Why a separate NLP process?
spaCy + scikit-learn models take 1–3 s and 300–800 MB to load. Isolating them gives: fast web start, independent restart after crashes/OOM, a clear "AI engine" switch in the Control Board, and a single place to swap local vs external providers. When the NLP engine is stopped, NLP tasks stay `queued` (nothing is lost) and the UI shows "AI engine offline".

### 2.3 Why a DB-backed task queue (no Redis/Celery)?
Celery/Redis would be an extra service to install and supervise on Windows. A `background_task` table polled by the worker (with `SELECT … FOR UPDATE SKIP LOCKED` on PostgreSQL and a short write-lock + lease timeout on SQLite) is sufficient for single-user/small-team desktop loads, survives restarts, and is visible in the UI.

---

## 3. Module responsibilities

| Module | Kind | Responsibility | Depends on |
|---|---|---|---|
| `backend/` | Django project + apps | Models, migrations, REST API (Django Ninja), auth/RBAC, audit log, task queue, analytics queries, reports | `ai_engine` (client), `data_import`, `scraping`, `jmi_shared` |
| `frontend/` | React + Vite + Tailwind + shadcn/ui + Plotly | SPA; built to `frontend/dist`, copied into backend static at build time | REST API only |
| `ai_engine/` | Pure Python library + loopback HTTP server | Preprocessing, extraction (title, skills, qualifications, experience, salary, location), classification, normalisation, trend/correlation maths, provider adapters (local, Ollama, OpenAI-compatible, Anthropic) | spaCy, NLTK, sklearn, pandas — **no Django** |
| `data_import/` | Pure Python library | Read CSV/JSON/XLSX, column mapping, type coercion, schema & mandatory-field validation, normalisation, dedupe keys, row-level error reports | pandas, openpyxl — **no Django** |
| `scraping/` | Pure Python library | Job-search provider adapters (API first), optional Scrapy/BS4/Selenium collectors, robots.txt + rate limiting; every request via NetGuard | `jmi_shared.netguard` |
| `database/` | Scripts + data | Backup/restore/integrity tooling, PostgreSQL setup notes, the **skill taxonomy seed** (skill names & aliases — reference vocabulary, not job data) | `jmi_shared` |
| `../jmi_desktop_control/` (separate project, package `jmi_control`) | PySide6 app | Supervisor, health, logs, settings, backup/restore, updates, uninstall | own contract module, psutil — **no project imports** |
| `../jmi_installer/` (separate project, package `jmi_installer`) | PySide6 wizard + build scripts | Install/upgrade/repair/uninstall, payload building, PyInstaller/AppImage/DEB/Inno Setup specs | own contract module — **no project imports** |
| `jmi_shared/` | Tiny pure-Python package | Paths (platformdirs), config file schema, version, NetGuard, secret-key handling, log setup | stdlib, platformdirs, cryptography, httpx |
| `tests/` | pytest | Unit, integration, offline-guarantee, E2E (Playwright), NLP evaluation | — |
| `deployment/` | Docker/WSL2, CI | Optional server mode with PostgreSQL; CI workflows that build Windows artefacts on Windows runners | — |
| `documentation/` | Markdown | This document set, user guide, admin guide | — |

> The Control Board and the installer are **independent projects** in sibling directories. They share no code with this project; they cooperate through the file/command/HTTP [runtime contract](runtime-contract.md) (principle P4).

---

## 4. Offline-first and the NetGuard

### 4.1 Default settings (first run)

| Setting | Default |
|---|---|
| Online Mode | **OFF** |
| External AI APIs | **OFF** |
| Web Scraping / Search APIs | **OFF** |
| Database | **SQLite** |
| Local NLP | **ON** |
| File Import | **ON** |

### 4.2 Enforcement (defence in depth)

1. **Single egress path.** All outbound HTTP in `ai_engine`, `scraping` and `backend` must use `jmi_shared.netguard.client(feature=...)`. It checks the current `AppSettings` and raises `NetworkDisabledError` unless `online_mode` **and** the specific feature flag (`external_ai`, `search_api`, `scraping`) are on.
2. **Socket guard.** On startup, every JMI Python process installs a guard on `socket.socket.connect` / `getaddrinfo` that permits only loopback (`127.0.0.0/8`, `::1`) and Unix sockets while offline. Third-party libraries that bypass NetGuard therefore still cannot reach the internet. Local Ollama (loopback) remains allowed.
3. **No implicit downloads.** spaCy models, NLTK corpora and fonts ship inside the installer payload; code never calls `spacy.cli.download` / `nltk.download` at runtime.
4. **Frontend.** No CDN assets: fonts, Plotly and icons are bundled by Vite. CSP `connect-src 'self'`.
5. **Test.** `tests/offline/` runs the full import→analyse→export flow with the socket guard in *strict* mode (any non-loopback connect fails the test).

### 4.3 Enabling online mode
Settings → Online. Switching ON runs a **validation pass**: required credentials present & decryptable, endpoint URLs well-formed (HTTPS required for non-loopback), selected model exists (provider "list models" call), search profile has keywords/locations/limits, rate limits set. Only when all pass is `online_mode` saved as ON. Each change is audit-logged.

---

## 5. Data flow

```
 File (CSV/JSON/XLSX) ──▶ Upload (API) ──▶ ImportBatch(created)
                                             │ worker
                                             ▼
                 data_import: read → map columns → coerce types → validate → normalise → dedupe key
                                             │                                    │
                                   valid rows ▼                         invalid ▼ ImportRowError
                                   Job (+Company, Location, Source)  (row #, field, message)
                                             │ enqueue nlp.process_jobs
                                             ▼
             NLP engine: clean text → skills/qualifications/experience/salary/location → classify category
                                             │
                                             ▼
                     JobSkill, JobQualification, Salary, Job.category, ProcessingRun stats
                                             │ enqueue analytics.snapshot
                                             ▼
               SkillTrendSnapshot (per skill × category × period) → dashboards / reports (PDF, CSV)

 Online (optional): SearchProfile ──▶ provider adapter ──▶ NetGuard ──▶ API ──▶ same normalise/dedupe path
```

**Deduplication key:** `sha256(normalised_title | normalised_company | normalised_location | posted_date)`; if the source supplies a stable external id, `(source_id, external_id)` is used first. Near-duplicates (same company+title within 14 days, TF-IDF cosine ≥ 0.92 on description) are flagged, not silently dropped.

---

## 6. AI/NLP design

| Task | Local method (default) | Optional provider |
|---|---|---|
| Preprocessing | HTML strip, Unicode NFKC, boilerplate removal, sentence split (spaCy), NLTK stopwords | — |
| Skill/technology extraction | spaCy `PhraseMatcher` over the **skill taxonomy** (canonical + aliases, case/punctuation-aware, e.g. `C#`, `.NET`, `scikit-learn`) + `EntityRuler` patterns for versioned tech (`Python 3`, `Java 17`) + context filter to reject false positives (`Go` the verb, `R` the letter, `Spark` in prose) | LLM extraction constrained to JSON schema, then mapped to taxonomy (unknown terms go to a **review queue**, never auto-created as canonical skills) |
| Skill normalisation | alias table → canonical skill; fuzzy (RapidFuzz ≥ 92) suggestions require admin approval | — |
| Job title | source field → cleaned; seniority tokens split out (`Senior`, `Lead`, `Intern`) | — |
| Qualifications | pattern library (degree level + field, certifications list e.g. AWS SAA, CKA) | LLM |
| Experience | regex grammar (`3+ years`, `3-5 yrs`, `minimum of five years`) with number-word parsing → `exp_min`, `exp_max` | — |
| Salary | regex + currency/period detection → `min`, `max`, `currency`, `period`; annualised only when period is known; FX conversion only with user-entered rates | — |
| Location | source field first; else spaCy GPE + location gazetteer from imported data; remote/hybrid detection | — |
| Classification | TF-IDF + Linear SVM / LogisticRegression trained on user-confirmed labels; until enough labels exist, keyword-rule classifier from `Category.keywords` | LLM zero-shot |
| Top-10 skills | `COUNT(DISTINCT job)` per skill per category in a period, with share % and `n` | — |
| Emerging tech | skills whose share grows ≥ X pp and ≥ Y relative growth between periods, minimum support `n ≥ 20` (configurable) | — |
| Correlation | co-occurrence matrix, Jaccard / lift; PMI with minimum support | — |
| Trends | monthly/weekly snapshots from `posted_at` (fallback `collected_at`, flagged) | — |

**Precision target (≥ 80%).** `tests/nlp_eval/` contains an evaluator: given a JSONL file of jobs with human-validated skill labels, it reports precision/recall/F1 per skill and overall. A validation dataset has to be built from **your real records** and checked by a person. The app includes an annotation screen (Admin → NLP Evaluation) to make that quick. We do not claim the 80% figure until it has been measured on that dataset.

---

## 7. Security

| Area | Design |
|---|---|
| Authentication | Django auth, Argon2 password hashing, session cookie (`HttpOnly`, `SameSite=Strict`) + CSRF token. The SPA is same-origin, so no tokens live in JS storage. Login throttling (5 failures/15 min per user+IP). |
| RBAC | Roles `admin`, `student`, `counselor`, `university`, mapped to Django Groups + permissions; every Ninja endpoint declares a required permission. Object-level scoping: university users see their own organisation's cohorts/reports. |
| Secrets | API keys encrypted with Fernet (AES-128-CBC + HMAC). The key lives in `<config>/secret.key` (0600 on Linux, user-only ACL on Windows); optional OS keyring. Keys are write-only in the API: the UI shows `••••abcd` only. |
| Logging | Structured JSON logs with a redaction filter (keys, tokens, `Authorization`, passwords). Rotating files, 10 × 5 MB. |
| Input validation | Pydantic schemas (Ninja) on every endpoint; file upload limits (size, extension and magic-byte check); formula-injection escaping in CSV/XLSX export. |
| API protection | Bound to `127.0.0.1` by default (LAN access is an explicit setting that requires HTTPS or an acknowledged warning); CSP, `X-Frame-Options`, rate limits on auth and expensive endpoints. |
| Audit | `AuditLog` for login/logout, settings changes, role changes, imports, deletes, backups/restores, online-mode toggles. |
| Integrity | SQLite WAL + `PRAGMA foreign_keys=ON`; startup `quick_check`; full `integrity_check` from the Control Board; backups verified by checksum and a test open. |

---

## 8. Packaging, installation and upgrades

### 8.1 Install layout (per user)

| | Windows | Linux |
|---|---|---|
| Program | `%LOCALAPPDATA%\JobMarketIntel\app\<version>\` | `~/.local/share/jobmarketintel/app/<version>/` |
| Runtime + venv | `…\runtime\python312\`, `…\venv\` | `…/runtime/python312/`, `…/venv/` |
| Data (DB, uploads, reports) | `%LOCALAPPDATA%\JobMarketIntel\data\` | `~/.local/share/jobmarketintel/data/` |
| Config + secret key | `%APPDATA%\JobMarketIntel\` | `~/.config/jobmarketintel/` |
| Logs / runtime state | `…\logs\`, `…\run\state.json` | `~/.local/state/jobmarketintel/` |
| Backups | `…\data\backups\` | `…/data/backups/` |

### 8.2 Installer pipeline

```
 build machine (per OS)                                   end-user machine
 ─────────────────────                                    ────────────────
 1. npm ci && vite build  ─▶ frontend/dist                 Installer wizard (frozen PySide6, no Python needed)
 2. pip wheel → wheelhouse/ (all deps + spaCy model)        1. System check (OS, arch, disk, RAM, VC++ runtime on Win, glibc on Linux)
 3. python-build-standalone 3.12 for target OS              2. Extract runtime/python312
 4. app wheel (backend, ai_engine, …)                       3. Create venv; pip install --no-index --find-links wheelhouse
 5. PyInstaller → installer wizard + control board          4. Write config; generate secret.key
 6. Package:                                                5. migrate; seed taxonomy; create admin (from wizard form)
    • Windows: Inno Setup → JMI-Setup-x.y.z.exe              6. Shortcuts (Start Menu/Desktop · .desktop file)
    • Linux:   AppImage (wizard + payload), .deb             7. Start services → health checks → "Open Application"
```

- **Offline install:** the full installer contains every wheel, the Python runtime and the spaCy model. Nothing is downloaded. Expected size is 600–900 MB, mostly PySide6, spaCy, pandas and scipy.
- **Upgrade:** new version goes to `app/<new>/` and a new venv. The installer stops services, makes a verified DB backup, runs migrations on a copy and swaps it in, then flips the `current` pointer. If anything fails, it restores the backup and keeps the old version (**rollback**).
- **Uninstall:** stops services and removes program, runtime, venv and shortcuts. It asks whether to keep or export data and backups; the default is to keep them.
- **Docker/WSL2:** optional `deployment/docker` (web + worker + nlp + PostgreSQL) for server/lab installs. The desktop install never requires it.

### 8.3 Build constraints
PyInstaller and Inno Setup do not cross-compile, so Windows artefacts are built on Windows (local machine or `windows-latest` CI runner via `deployment/ci/`). Linux artefacts are built and tested on Linux.

---

## 9. Technology versions (pinned at Phase 2)

| Component | Choice | Reason |
|---|---|---|
| Python | 3.12 (bundled) | Widest wheel support for spaCy/sklearn/PySide6 |
| Django | 5.2 LTS | LTS until 2028 |
| API | django-ninja 1.x | Pydantic schemas, OpenAPI docs at `/api/v1/docs` (admin only) |
| WSGI server | waitress | Pure Python, works on Windows |
| Static | WhiteNoise | Serve SPA without nginx |
| NLP | spaCy 3.8 + `en_core_web_sm` (bundled), NLTK data (bundled), scikit-learn, RapidFuzz | Offline |
| Import | pandas, openpyxl | CSV/JSON/XLSX |
| Reports | ReportLab (PDF), Plotly + Kaleido (chart images in PDF) | Offline |
| Collection | httpx (APIs), Scrapy/BS4 (permitted sites), Selenium (opt-in, only where terms allow) | |
| Desktop | PySide6 6.8, psutil | |
| Frontend | React 18, Vite, Tailwind, shadcn/ui (JS variant), react-plotly.js, TanStack Query, React Router | No TypeScript |
| Tests | pytest, pytest-django, Vitest, Playwright | |

---

## 10. Open items needing your input

1. **Structured job-search file:** the importer stays schema-agnostic until you provide it. After that we will build a saved mapping preset for it.
2. **Real data volume:** the acceptance criterion of ≥ 1,000 real job records must come from your file(s) or an online provider you are licensed to use. The system will not generate jobs.
3. **Validated NLP test set:** about 200–300 of your records need to be human-labelled (with the in-app annotation tool) before skill-extraction precision can be measured.
4. **Online providers:** which job-search APIs (e.g. Adzuna, USAJobs, provider-specific feeds) and AI providers you hold credentials for. The adapters are modular, so this can wait.
