# 04 — UI Wireframes

Every number in these wireframes is shown as `▒▒` or `{n}`: real values come from the database. With no data, each widget shows an **empty state** that links to the import page. No placeholder figures are ever displayed.

---

## A. Web application (React SPA)

### A1. Layout shell
```
┌──────────────────────────────────────────────────────────────────────────────────────┐
│ ◧ JMI   [ Search jobs, skills…        ⌘K ]          ● Offline mode    (AS) Admin ▾  │
├───────────────┬──────────────────────────────────────────────────────────────────────┤
│ ▣ Dashboard   │                                                                      │
│ ▤ Jobs        │                         page content                                 │
│ ◆ Skills      │                                                                      │
│ ◎ Skill Gap   │                                                                      │
│ $ Salary & Exp│                                                                      │
│ ⌖ Locations   │                                                                      │
│ ⇪ Import      │                                                                      │
│ ▦ Reports     │                                                                      │
│ ─────────     │                                                                      │
│ ⚙ Settings*   │   * admin only          ● badge: green "Online" / grey "Offline"     │
│ ⛨ Admin*      │                                                                      │
└───────────────┴──────────────────────────────────────────────────────────────────────┘
```

### A2. Dashboard
```
┌ Filters ─────────────────────────────────────────────────────────────────────────────┐
│ Category [All ▾]  Country [All ▾]  Period [Last 12 months ▾]  Granularity [Month ▾]   │
└──────────────────────────────────────────────────────────────────────────────────────┘
┌ Jobs ──────┐┌ Companies ─┐┌ Distinct skills ┐┌ With salary ┐┌ Last import ──────────┐
│   {n}      ││   {n}      ││   {n}           ││  {n} ({%})  ││ {date} · {file}       │
└────────────┘└────────────┘└─────────────────┘└─────────────┘└───────────────────────┘
┌ Top 10 skills — {category} (n = {jobs}) ────────┐┌ Skill demand trend ──────────────────┐
│ Python        ████████████████████  ▒▒%         ││  ▒                                   │
│ SQL           ███████████████       ▒▒%         ││   ▒▒   ╱╲      ← top 5, toggleable   │
│ …                                               ││ ──────────────────────────────────── │
│ [AI] [ML] [Data Science] [Cloud] [+custom]      ││  Jan  Feb  Mar …                     │
└─────────────────────────────────────────────────┘└──────────────────────────────────────┘
┌ Emerging technologies ─────────────────────────┐┌ Jobs by category over time ──────────┐
│ Skill     Share then → now   Δ pp   n          ││  stacked area                        │
│ ▒▒▒▒      ▒▒% → ▒▒%          +▒▒    ▒▒         ││                                      │
│ (min support n ≥ 20, thresholds in Settings)   ││                                      │
└────────────────────────────────────────────────┘└──────────────────────────────────────┘

Empty state (no jobs):
┌──────────────────────────────────────────────────────────────┐
│  No job data yet.                                            │
│  Import a CSV, JSON or Excel file to start analysing.        │
│                    [ ⇪ Import data ]                         │
└──────────────────────────────────────────────────────────────┘
```

### A3. Jobs — search and list
```
┌──────────────────────────────────────────────────────────────────────────────────────┐
│ [ full-text search…                     ] Category[▾] Skill[multi ▾] Country[▾]      │
│ Remote[▾] Seniority[▾] Exp [0]–[10] yrs  Salary ☐ has salary   Posted [from]–[to]    │
├──────────────────────────────────────────────────────────────────────────────────────┤
│ ☐ Title                 Company      Location        Category   Skills       Posted │
│ ☐ ML Engineer           ▒▒▒▒         Berlin, DE      ML         Python, …    ▒▒▒▒   │
│ …                                                                                    │
├──────────────────────────────────────────────────────────────────────────────────────┤
│ {n} results   ◀ 1 2 3 … ▶   25/page ▾          [Export CSV]  [Re-run NLP on selected] │
└──────────────────────────────────────────────────────────────────────────────────────┘
```

### A4. Job detail
```
┌ ML Engineer · ▒▒▒▒ GmbH · Berlin, DE (hybrid) · posted ▒▒▒▒ · source: import #12 ─────┐
│ Category: Machine Learning (model, 0.87) [change ▾]   Seniority: Senior  Exp: 3–5 yrs  │
│ Salary: 70,000–85,000 EUR / year  (pattern)                                          │
├ Extracted skills ─────────────────────────────┬ Description (matches highlighted) ───┤
│ Python ●required  (phrase, 1.00)  [✕]          │ …experience with ⟦Python⟧ and         │
│ PyTorch ●required (phrase, 1.00)  [✕]          │ ⟦PyTorch⟧, familiarity with ⟦AWS⟧…   │
│ AWS ○nice-to-have (phrase, 0.95)  [✕]          │                                      │
│ [+ add skill]                                  │                                      │
├ Qualifications ────────────────────────────────┤                                      │
│ MSc Computer Science (required)                │                                      │
└────────────────────────────────────────────────┴──────────────────────────────────────┘
  Manual corrections are saved with method = manual and feed the classifier and evaluation set.
```

### A5. Skill gap analysis (Student / Counselor)
```
┌ Target ──────────────────────────────────────────────────────────────────────────────┐
│ Category [Machine Learning ▾]   Country [Any ▾]   Seniority [Junior ▾]               │
│ Student: [me ▾] (counselor/university can pick a student or cohort)                  │
├ Your skills ────────────────────┬ Market demand (n = {jobs}) ─────────────────────────┤
│ Python ★★★★☆   [✕]              │ Skill        Demand   You     Gap                   │
│ SQL    ★★★☆☆   [✕]              │ Python       ▒▒%      ✔       —                     │
│ [+ add skill ▾]                 │ PyTorch      ▒▒%      ✘       HIGH                  │
│                                 │ Docker       ▒▒%      ✘       MED                   │
├─────────────────────────────────┴─────────────────────────────────────────────────────┤
│ Coverage of top-10 demanded skills: {x}/10   Weighted coverage: {%}                  │
│ Frequently co-required with your skills: ▒▒▒▒, ▒▒▒▒ (lift ▒▒)                         │
│                                                     [Download PDF]  [Save snapshot]  │
└──────────────────────────────────────────────────────────────────────────────────────┘
```

### A6. Salary and experience
```
┌ Filters: Category · Country · Currency [EUR ▾] · Period [annual] ────────────────────┐
├ Salary distribution by category (box) ──────┬ Salary vs required experience (scatter)┤
│   ┬    ┬                                    │   ·  ·   ·                            │
│  ┌┴┐  ┌┴┐                                   │      · ·  ·  ·                        │
│  └┬┘  └┬┘                                   │                                       │
│  AI   ML  DS  Cloud                         │   0  2  4  6  8 yrs                   │
├─────────────────────────────────────────────┴───────────────────────────────────────┤
│ Coverage: {n} of {N} jobs have salary data ({%}). Mixed currencies are not converted  │
│ unless rates are set in Settings → Currency.                                          │
└───────────────────────────────────────────────────────────────────────────────────────┘
```

### A7. Locations
```
┌ Choropleth (offline world GeoJSON bundled) ────────────┬ Top cities ───────────────────┐
│          ▒▒▒  ▒▒                                       │ City        Jobs  Top skill   │
│        ▒▒▒▒▒▒▒▒                                        │ ▒▒▒▒        ▒▒    ▒▒▒▒        │
│                                                        │                               │
├────────────────────────────────────────────────────────┴───────────────────────────────┤
│ Remote ▒▒% · Hybrid ▒▒% · Onsite ▒▒% · Unknown ▒▒%     Skill × Country heatmap  [open] │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

### A8. Import wizard (4 steps)
```
 ①Upload ──── ②Map columns ──── ③Validate ──── ④Import & process

 ① ┌─────────────────────────────────────────────┐
   │   Drop CSV / JSON / XLSX here or [Browse]   │  Max 200 MB
   │   Mapping preset: [— new mapping — ▾]       │
   │   Options: encoding [auto] delimiter [auto] │
   │            sheet [▾]  JSON records path [$] │
   └─────────────────────────────────────────────┘

 ② Target field          Required  Source column            Transform
   title                 ●         [Job Title       ▾]       trim
   company               ●         [Employer        ▾]       trim
   description           ○         [Details         ▾]       strip_html
   location_city         ○         [City            ▾]
   posted_at             ○         [Date Posted     ▾]       date: [auto ▾]
   salary_text           ○         [— none —        ▾]
   skills (pre-listed)   ○         [Tags            ▾]       split: [;]
   …  [+ custom field → raw_record]                [Save as preset: ________ ]
   Preview (first 20 rows mapped) ▸

 ③ Rows: {N}   ✔ valid {v}   ⚠ duplicates {d}   ✘ errors {e}
   Row  Field       Problem
   14   title       missing (mandatory)
   88   posted_at   unparseable "32/13/2024"
   [Download error report CSV]     ☐ Import valid rows only     [Back] [Import]

 ④ ████████████░░░░  63%  importing → NLP processing → trend snapshot
   (runs in background; you can leave this page — see Import history)
```

### A9. Import history
```
 #   File               Uploaded by  Date      Rows  Imported  Dup  Errors  Status   ⋯
 12  jobs_2025.xlsx     admin        ▒▒▒▒      ▒▒    ▒▒        ▒▒   ▒▒      done     [errors][re-process][delete batch]
```

### A10. Reports
```
 Report type [Top skills ▾]  Category [▾]  Country [▾]  Period [▾]  Format (•)PDF ( )CSV
 [Generate]  → background task → appears below
 Generated   Type         Params                 By       File
 ▒▒▒▒        Top skills   ML, DE, 2025-01..06    admin    [⤓ PDF]
```

### A11. Settings (admin)
```
 Tabs: [General] [Online & Privacy] [AI Providers] [Search Providers] [Search Profiles] [Categories] [Currency] [NLP]

 Online & Privacy
 ┌──────────────────────────────────────────────────────────────────────────────┐
 │ Online mode                 [ OFF ●───]   Last validated: never                │
 │   External AI APIs          [ OFF ]       (disabled while Online mode is OFF)  │
 │   Job search APIs           [ OFF ]                                            │
 │   Web scraping              [ OFF ]       ⓘ respects robots.txt & site terms   │
 │ Local NLP                   [ ON  ]                                            │
 │ File import                 [ ON  ]                                            │
 │                                                                                │
 │ [Validate & enable online mode]                                                │
 │  ✔ AI provider "Ollama local" reachable, model qwen3:4b present                │
 │  ✘ Search provider "Adzuna": app_key missing                                   │
 │  → Online mode stays OFF until all checks pass.                                │
 └──────────────────────────────────────────────────────────────────────────────┘

 AI Providers                                                        [+ Add provider]
 Name           Provider            Endpoint                 Model        Key      Default
 Local NLP      local               —                        spaCy sm     —        ●
 Ollama local   ollama              http://127.0.0.1:11434   [qwen3:4b▾]  —        ○   [Test]
 OpenAI-compat  openai_compatible   https://…                gpt-…        ••••a1f2 ○   [Test]

 Search Profiles
 Name  Provider  Countries  Cities  Categories  Keywords  Dates  Limit  Schedule  Enabled
```

### A12. Admin
```
 Tabs: [Users] [Roles & Permissions] [Organizations] [Audit log] [Skill taxonomy] [Skill candidates] [NLP evaluation] [System]

 Audit log:  Time   Actor   Action               Object            IP          Changes
             ▒▒▒▒   admin   settings.online_off  AppSettings:1     127.0.0.1   {…}
 NLP evaluation: annotate sample → [Run evaluation] → precision / recall / F1 per skill (with n)
```

### A13. Role access matrix

| Page / action | Admin | Counselor | University | Student |
|---|:-:|:-:|:-:|:-:|
| Dashboard, Jobs, Skills, Salary, Locations | ✔ | ✔ | ✔ | ✔ |
| Skill gap (self) | ✔ | ✔ | ✔ | ✔ |
| Skill gap for other students / cohorts | ✔ | ✔ (assigned) | ✔ (own org) | ✘ |
| Import data | ✔ | ✔ | ✔ | ✘ |
| Edit job extractions / taxonomy | ✔ | ✘ | ✘ | ✘ |
| Reports | ✔ | ✔ | ✔ | own skill-gap only |
| Settings, online mode, providers | ✔ | ✘ | ✘ | ✘ |
| Users, roles, audit log | ✔ | ✘ | own org users (read) | ✘ |

---

## B. Desktop Control Board (PySide6)

```
┌ JMI Control Board ─────────────────────────────────────────────────────────── ─ □ ✕ ┐
│ [▶ Start All] [■ Stop All] [⟳ Restart All]      [🌐 Open Application]     v0.1.0    │
├──────────────┬────────────────────────────────────────────────────────────────────────┤
│ ▣ Dashboard  │ Overall: ● Healthy (4/4 enabled services up)    Mode: Offline           │
│ ⚙ Services   │ ┌ CPU ─────────┐ ┌ RAM ─────────┐ ┌ Database ───────────┐ ┌ AI ─────────┐ │
│ ☰ Logs       │ │ ▁▂▃▂▁  ▒▒%   │ │ ▒▒▒ MB (JMI) │ │ SQLite · ▒▒ MB      │ │ spaCy sm ✔  │ │
│ ⛁ Backup     │ │              │ │              │ │ quick_check: ok     │ │ Ollama: n/a │ │
│ ⇧ Updates    │ └──────────────┘ └──────────────┘ └─────────────────────┘ └─────────────┘ │
│ ⚒ Settings   │                                                                        │
│ ⌫ Uninstall  │ Service            Status      PID    Uptime  CPU  RAM   Restarts        │
│              │ Backend (web)      ● running   4121   02:13   1%   140M  0  [■][⟳][☰]    │
│              │ Frontend (static)  ● served    —      —       —    —     —  [toggle]     │
│              │ AI/NLP engine      ● running   4130   02:13   0%   520M  0  [■][⟳][☰]    │
│              │ Background worker  ● running   4133   02:13   0%   110M  0  [■][⟳][☰]    │
│              │ Job scraper        ○ disabled  —      —       —    —     —  Offline mode │
│              │ Database           ● ok        —      —       —    —     —  [check][⛁]   │
│              │ Ollama (optional)  ○ not found —                            [locate…]    │
│              ├────────────────────────────────────────────────────────────────────────┤
│              │ Live log (all services)  filter [All ▾] [level ▾]  [⏸] [copy] [open dir]│
│              │ 21:04:11 web    INFO  GET /api/v1/health 200 3ms                        │
│              │ 21:04:12 worker INFO  task nlp.process_jobs#88 done (250 jobs)          │
│ [⏻ Exit]     │                                                                        │
└──────────────┴────────────────────────────────────────────────────────────────────────┘

On close:
┌ Exit Control Board ─────────────────────────────────────┐
│ Services are still running.                              │
│ (•) Keep services running in the background              │
│ ( ) Stop all services and exit                           │
│ ☐ Remember my choice              [Cancel]   [Exit]      │
└──────────────────────────────────────────────────────────┘
```

**Supervisor behaviour**
- PID file `run/state.json` stores `{service: {pid, create_time, port, started_at}}`. On launch the board **re-attaches** to live processes; it verifies `psutil.Process(pid).create_time()` to avoid PID-reuse mistakes.
- Graceful stop: POSIX `SIGTERM`, Windows `CTRL_BREAK_EVENT` (processes run in their own process group), wait 10 s, then kill the process tree.
- Crash detection: unexpected exit or 3 failed health checks ⇒ restart with backoff (2 s, 5 s, 15 s). More than 3 crashes in 5 min ⇒ `failed` state and a notification.
- Port conflicts are detected before start, with an offer to pick a free port (saved to config).
- Works when Django is broken: the board only reads `config.toml`, `state.json` and log files, and probes ports. Database backup/restore/integrity run via `database/*.py` using `sqlite3` directly.

---

## C. Installer wizard (PySide6, frozen)

```
 ① Welcome ─ ② Licence ─ ③ System check ─ ④ Location ─ ⑤ Administrator ─ ⑥ Install ─ ⑦ Finish

 ③ System check
   ✔ OS: Windows 11 23H2 x64 / Ubuntu 24.04 x86_64
   ✔ Disk: 1.8 GB free required, 41 GB available
   ✔ RAM: 2 GB minimum (8 GB detected)
   ✔ Microsoft VC++ runtime (bundled — will install if missing)
   ⚠ Port 8740 in use → will use 8750
   ✔ Offline payload complete (checksums verified)

 ⑤ Administrator account
   Username [admin____]  Email [__________]  Password [••••••] Confirm [••••••]  strength ▮▮▮▯

 ⑥ Install
   ✔ Extract Python 3.12 runtime
   ✔ Create virtual environment
   ▸ Install dependencies (offline wheelhouse)  ███████░░░ 71%
   · Install frontend build
   · Create database & run migrations
   · Seed reference vocabularies
   · Create administrator
   · Create shortcuts
   · Start services & verify health
   [Show details ▾]                                           [Cancel → rollback]

 ⑦ Finish:  ☑ Launch Control Board   ☑ Open application in browser   [Finish]
```

Upgrade mode shows the current → new version, an automatic backup notice and a migration step. Uninstall mode offers (•) keep data and backups ( ) export data then delete ( ) delete everything (typed confirmation required).
