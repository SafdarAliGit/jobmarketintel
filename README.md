# AI Job Market Intelligence (JMI)

> **Double-click launchers** (no terminal needed): `Setup` (Python env, all packages, spaCy model, frontend build, database, admin account — safe to re-run) and `Run Application` (starts everything and opens the browser; close the window to stop). Linux: the `.desktop` files · Windows: the `.bat` files. The scripts are in `launchers/`.

Offline-first desktop application that imports job postings, extracts skills/qualifications/salary/experience/location
with local NLP, and analyses demand for **AI, Machine Learning, Data Science and Cloud Computing** (plus any categories
you add). Runs on **Windows 10/11 and Linux**; no internet, no Node.js and no terminal are needed by end users.

| Layer | Technology |
|---|---|
| Backend | Python 3.12 · Django 5.2 LTS · Django Ninja · SQLite (default) / PostgreSQL · waitress · WhiteNoise |
| Frontend | React 18 (JavaScript) · Vite · Tailwind CSS · shadcn-style components · Plotly.js (offline maps) |
| AI / data | spaCy · scikit-learn · NLTK · pandas/NumPy · RapidFuzz · optional Ollama / OpenAI-compatible / Anthropic |
| Collection | httpx API adapters · BeautifulSoup · Scrapy · Selenium (opt-in, robots.txt-aware) |
| Desktop (separate projects) | `../jmi_desktop_control` (PySide6 Control Board) · `../jmi_installer` (wizard, PyInstaller, AppImage/.deb, Inno Setup) |

## Documentation
- [**Runtime contract**](documentation/runtime-contract.md) (how the Control Board and installer work with this project) · [**Acceptance status**](documentation/06-acceptance-status.md) · [Architecture](documentation/01-architecture.md) · [ERD](documentation/02-erd.md) · [Project structure](documentation/03-project-structure.md) · [UI wireframes](documentation/04-ui-wireframes.md) · [Delivery plan](documentation/05-delivery-plan.md)
- [User guide](documentation/user-guide.md) · [Import guide](documentation/import-guide.md) · [Online & AI providers](documentation/online-providers.md) · [Administrator guide](documentation/admin-guide.md)

## Developer quick start (Linux; Windows analogous)
```bash
uv venv --python 3.12 && source .venv/bin/activate
uv pip install -e ".[dev]"
python -m spacy download en_core_web_sm
(cd frontend && npm ci && npm run build)
export JMI_HOME=$PWD/.jmi_dev                       # portable dev data dir
python backend/manage.py migrate && python backend/manage.py seed_reference
JMI_ADMIN_PASSWORD='choose-a-strong-one' python backend/manage.py create_admin --username admin
# run directly (no Control Board needed):
python -m ai_engine.server --port 8741 &  python -m backend.manage run_worker &
python -m waitress --listen=127.0.0.1:8740 backend.config.wsgi:application   # → http://127.0.0.1:8740
```
Or supervise it with the independent Control Board (`../jmi_desktop_control`, see its README).
Frontend hot reload: Control Board → Settings → Developer mode (or `npm run dev` in `frontend/`, proxies `/api` to the backend).

## Tests
```bash
pytest                                               # unit, API, offline, NLP dev-set
(cd frontend && npm test)                            # Vitest
JMI_E2E_URL=http://127.0.0.1:8740 JMI_E2E_PASSWORD=… pytest tests/e2e -p no:django   # browser E2E on a running install
python -m tests.nlp_eval.evaluate my_validated.jsonl --min-precision 0.8               # precision on YOUR labelled data
```

## Installers and Control Board
They are separate projects next to this one: `../jmi_installer` (builds the offline payload from this project, the Control Board and itself; see its README) and `../jmi_desktop_control`. Optional server deployment: `deployment/docker/`.

## Data policy
JMI never generates job records or market statistics. Reference vocabularies (skill taxonomy, categories, qualification
names) are seeded; everything else comes from files you import or providers you explicitly enable.
# jobmarketintel
