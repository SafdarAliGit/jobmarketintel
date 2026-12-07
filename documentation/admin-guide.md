# Administrator Guide

## Installation
- **Windows 10/11**: run `JobMarketIntel-Setup-<version>.exe`. Per-user install, no administrator rights, no internet required.
- **Linux**: run `JobMarketIntel-Setup-<version>-x86_64.AppImage` (make it executable first), or install
  `jobmarketintel-setup_<version>_amd64.deb` and start *“AI Job Market Intelligence — Install for my account”* from the menu.
The wizard checks the system, picks free ports, installs the bundled Python runtime and libraries into a private virtual
environment, builds the database, seeds reference vocabularies, creates the administrator, adds shortcuts and verifies
that all services become healthy.

Unattended install (IT deployment): `jmi-setup --headless --admin-user admin` with the password in `JMI_ADMIN_PASSWORD`.
Portable install (everything incl. data in one folder): add `--portable <dir>`.

## Locations
| | Windows | Linux |
|---|---|---|
| Program, runtime, venvs | `%LOCALAPPDATA%\JobMarketIntel` | `~/.local/share/jobmarketintel` |
| Database, uploads, reports, backups | `…\data` | `…/data` |
| `config.toml`, secret keys | `%APPDATA%\JobMarketIntel` | `~/.config/jobmarketintel` |
| Logs, PID/state files | `%LOCALAPPDATA%\JobMarketIntel\logs`, `\run` | `~/.local/state/jobmarketintel/` |

`secret.key` encrypts stored API keys. **Back it up together with the database**; without it stored credentials
cannot be decrypted (they can simply be re-entered).

## Control Board
Starts/stops/restarts each service, shows health, CPU/RAM, PIDs and a live log. Crashed services restart automatically
(2 s / 5 s / 15 s back-off; after more than 3 crashes in 5 minutes the service is marked *failed*). Services keep running
when the Control Board is closed (unless you choose to stop them) and are re-attached when it is reopened. It works even
if Django is broken: it only reads `config.toml`, PID files, heartbeats and logs.

## Backups
Control Board → *Backup / Restore*: create (consistent online snapshot, checksum + full integrity check), verify, restore
(stops services, keeps a safety copy of the current DB, applies migrations, restarts), integrity check, compact, and
JSON export/import (used to move between SQLite and PostgreSQL). The web app (Administration → System) can also create
and download backups.

## Upgrades and rollback
Run the newer installer, or Control Board → *Updates → Install update package*. The installer stops services, makes a
`pre-upgrade` backup, installs the new version beside the old one, runs migrations on a **copy** of the database and only
swaps it in after an integrity check. Any failure restores the previous version and data. *Roll back to the previous
version* is available afterwards (restores the pre-upgrade backup).

## PostgreSQL (optional)
See `database/postgresql.md`. Control Board → Settings → Database engine → PostgreSQL, enter connection details,
*Test PostgreSQL connection*, *Save*. Migrations and reference data are applied automatically.

## Security notes
- The server listens on `127.0.0.1` only. *Allow access from other computers* exposes plain HTTP to your network — put an
  HTTPS reverse proxy in front if you need that.
- Passwords are hashed with Argon2; logins are throttled (account lock 15 minutes after 5 failures).
- Session cookies are HttpOnly + SameSite=Strict, all state-changing API calls require a CSRF token, and responses carry a
  strict Content-Security-Policy.
- Logs redact API keys, tokens and passwords. The audit log records logins, settings, user/role changes, imports,
  deletions, backups and online-mode changes.

## Measuring NLP quality
Administration → *NLP & evaluation*: annotate randomly sampled jobs (make the skill list exactly what the posting says),
then *Evaluate now* to get precision/recall/F1 overall and per skill. Annotate 200–300 jobs for a meaningful estimate.
The same scoring is available offline on a JSONL file: `python -m tests.nlp_eval.evaluate validated.jsonl --min-precision 0.8`.

## Troubleshooting
| Symptom | Fix |
|---|---|
| “port … is already in use” | another program uses the port — change ports in Control Board → Settings |
| Service *failed* | open *Logs* (`<service>.out.log` shows start-up tracebacks), fix, press ▶ |
| “a different program is answering on this port” | the configured port belongs to another application — change it |
| Import stuck in *processing* | ensure *Background worker* and *AI/NLP engine* are running; jobs wait in the queue meanwhile |
| Charts empty | import data; check filters; trends need dated jobs in ≥ 2 periods |
