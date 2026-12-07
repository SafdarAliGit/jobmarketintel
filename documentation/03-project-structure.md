# 03 — Project Structure

```
pysites/
├── jmi_desktop_control/           # independent project: PySide6 Control Board (package jmi_control)
├── jmi_installer/                 # independent project: installer + payload/package builders (package jmi_installer)
└── jobmarketintel/                # this Django project

jobmarketintel/
├── README.md
├── pyproject.toml                 # one Python project; extras: [dev], [postgres], [online], [desktop]
├── requirements/                  # pinned lock files per OS (uv pip compile)
│   ├── base.lock  desktop.lock  online.lock  dev.lock
├── Makefile / tasks.py            # developer shortcuts (dev only; end users never need these)
│
├── jmi_shared/                    # NO Django. Used by everything incl. control board & installer
│   ├── paths.py                   # platformdirs-based app/data/config/log/run dirs
│   ├── config.py                  # config.toml schema (ports, db engine, dev mode)
│   ├── netguard.py                # egress gate + loopback-only socket guard
│   ├── secrets.py                 # Fernet key management, encrypt/decrypt helpers
│   ├── logging_setup.py           # JSON logs + secret redaction filter
│   └── version.py
│
├── backend/                       # Django project
│   ├── manage.py
│   ├── config/                    # settings/{base,dev,prod,test}.py, urls.py, wsgi.py, api.py (NinjaAPI root)
│   └── apps/
│       ├── accounts/              # User, Role (editable permission sets), Organization, StudentSkill, RBAC, auth API
│       ├── core/                  # AppSettings, AuditLog, DB task queue + worker loop, cron, health, security headers, SPA view
│       ├── jobs/                  # Job, Company, Location, Source, Category, Skill/Alias/Candidate, Qualification,
│       │                          # JobSkill, Salary, CurrencyRate, ProcessingRun, SkillAnnotation; NLP client, FTS5 search
│       ├── imports/               # ImportMapping, ImportBatch, ImportRowError — wraps the data_import library
│       ├── analytics/             # SkillTrendSnapshot, Report; analytics services, PDF/CSV report generation
│       └── online/                # AIProviderConfig, SearchProviderConfig, SearchProfile, CollectionRun, validation gate
│
├── frontend/                      # React (JavaScript only) + Vite + Tailwind + shadcn/ui
│   ├── package.json  vite.config.js  tailwind.config.js  components.json (shadcn, tsx: false)
│   ├── index.html
│   └── src/
│       ├── main.jsx  App.jsx  routes.jsx
│       ├── api/                   # fetch client (CSRF), TanStack Query hooks per resource
│       ├── auth/                  # AuthProvider, RequireRole
│       ├── components/ui/         # shadcn components (JS)
│       ├── components/charts/     # Plotly wrappers: BarTopSkills, TrendLines, Heatmap, GeoMap, BoxSalary
│       ├── pages/                 # Dashboard, Jobs, JobDetail, Skills, SkillGap, Salary, Locations,
│       │                          # Imports (wizard + history), Reports, Settings/*, Admin/*
│       └── lib/                   # formatters, empty-state helpers
│
├── ai_engine/                     # NO Django
│   ├── preprocessing.py
│   ├── extractors/                # skills.py, qualifications.py, experience.py, salary.py, location.py, title.py
│   ├── classify/                  # rules.py, model.py (sklearn), training.py
│   ├── analytics/                 # topn.py, trends.py, emerging.py, correlation.py (pandas/numpy)
│   ├── providers/                 # base.py, local.py, ollama.py, openai_compatible.py, anthropic.py
│   ├── pipeline.py                # process(job_dict, taxonomy) -> ExtractionResult
│   ├── server.py                  # loopback HTTP service (/health, /extract, /classify, /reload-taxonomy)
│   └── models/                    # trained classifier artefacts (generated, git-ignored)
│
├── data_import/                   # NO Django
│   ├── readers.py                 # csv (encoding/delimiter sniff), json (records / json_path), xlsx (sheet)
│   ├── mapping.py                 # column map + transforms DSL
│   ├── schema.py                  # target schema, mandatory fields, type coercion
│   ├── normalize.py               # titles, companies, locations, dates, employment type
│   ├── dedupe.py                  # dedupe_hash, near-duplicate detector
│   └── report.py                  # row error collection, summary
│
├── scraping/                      # NO Django; every request via jmi_shared.netguard
│   ├── base.py                    # ProviderAdapter interface, RateLimiter, RobotsCache
│   ├── adapters/                  # API adapters (one file each), registered via entry points
│   ├── spiders/                   # Scrapy spiders for sites whose terms permit it
│   └── selenium_driver.py         # opt-in, only where permitted; no anti-bot evasion
│
├── database/
│   ├── seeds/                     # skill_taxonomy.yaml, qualifications.yaml, categories.yaml, roles.yaml
│   ├── backup.py  restore.py  integrity.py
│   └── postgresql.md
│
├── tests/
│   ├── unit/  integration/  api/
│   ├── offline/                   # strict socket guard end-to-end
│   ├── nlp_eval/                  # precision/recall evaluator (needs validated dataset)
│   └── e2e/                       # Playwright against built app
│
├── deployment/
│   ├── docker/                    # Dockerfile, compose.yml (web, worker, nlp, postgres)
│   ├── wsl2.md
│
└── documentation/
    ├── 01-architecture.md  02-erd.md  03-project-structure.md  04-ui-wireframes.md  05-delivery-plan.md
    ├── user-guide.md  admin-guide.md  import-guide.md  online-providers.md
```

## Import-boundary rules

- `jmi_shared` imports nothing from the project.
- `ai_engine` and `scraping` may import `jmi_shared` only; `data_import` may also use the pure extractors in `ai_engine`. None of them import Django.
- The Control Board (`../jmi_desktop_control`) and installer (`../jmi_installer`) are separate projects and import nothing from here (see `runtime-contract.md`).
- `backend` may import everything above.
- `frontend` talks to `backend` over HTTP only.

> Implementation note: the planned separate `skills`, `nlp`, `reports` and `tasks` Django apps were merged into
> `jobs`, `analytics` and `core` to avoid circular foreign keys; responsibilities are unchanged.
