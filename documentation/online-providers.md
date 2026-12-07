# Online Mode, Search Providers and AI Providers

Offline is the default and **no network request is ever made** while it is off. Two independent safeguards enforce this:
every outbound HTTP call goes through NetGuard, and each JMI process blocks socket connections to non-local addresses.
Only connections to this computer (e.g. a local Ollama server) are permitted while offline.

## Enabling online mode
Web app → **Settings → Online & Privacy**: choose the features (external AI, job-search APIs, web scraping) and press
**Validate & enable**. JMI checks each enabled provider (credentials present, HTTPS endpoint, live test call, model exists)
and each enabled search profile (keywords, limits, valid schedule). Online mode switches on only if *every* check passes.
All changes are written to the audit log.

## Job-search adapters
| Adapter | Key needed | Notes |
|---|---|---|
| `adzuna` | app_id + app_key (developer.adzuna.com) | 19 countries; predicted (non-advertised) salaries are discarded |
| `usajobs` | API key + registered e-mail | US federal jobs |
| `remotive` | none | remote jobs; at most 4 runs/day enforced; credit Remotive and link to postings |
| `arbeitnow` | none | European job board; keywords filtered locally |
| `generic_json` | optional | any JSON API — configure URL template, results path and field map in *Options* |
| `html_listing` | none | opt-in BeautifulSoup collector for sites whose terms allow it; robots.txt and Crawl-delay honoured; stops on CAPTCHA/anti-bot pages |
| `browser_listing` | none | Selenium variant for JavaScript-rendered pages (same rules; needs a browser driver) |

Rate limits are set per provider (requests/minute). A **search profile** defines keywords, countries, cities, dates, result
limit and an optional cron schedule (`0 6 * * 1` = Mondays 06:00). Scheduled runs are executed by the *Job scraper*
service in the Control Board, which can only start while online search or scraping is enabled.

You are responsible for using providers and websites in line with their terms of service.

## AI providers (optional)
Local spaCy-based extraction always runs. Optionally an LLM can suggest extra skills (mapped onto the taxonomy; unknown
terms go to *Administration → Skill candidates* for review — they never become skills automatically).
- **Ollama** (local, works offline): endpoint `http://127.0.0.1:11434`, pick an installed model.
- **OpenAI-compatible**: base URL incl. `/v1`, model id, API key.
- **Anthropic Claude**: API key; default model `claude-opus-5-5` (uses the official `anthropic` SDK, with server-side fallback on refusals).
Keys are stored encrypted (Fernet, key file readable only by your user) and are never displayed again.
