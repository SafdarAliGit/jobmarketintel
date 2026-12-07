# Import Guide (CSV · JSON · Excel)

The importer does **not** assume any file layout. You map your columns to JMI fields once and can save the mapping as a preset.

## Steps
1. **Upload** — drop a `.csv/.tsv/.txt`, `.json/.jsonl` or `.xlsx` file (≤ 200 MB). Encoding (UTF-8, UTF-16, Windows-1252, Latin-1), delimiter (`, ; tab |`), Excel sheet and the list of records inside a JSON document are detected automatically and can be overridden.
2. **Map columns** — JMI suggests a column for each field based on its name. Check every suggestion. Tick **Required** for fields that must be present (only *title* by default). Optional **transforms** per field:

| Transform | Effect |
|---|---|
| `trim`, `lower`, `upper`, `title` | text cleanup |
| `strip_html` | remove HTML markup |
| `split:;` | split a list column (e.g. skills) by `;` |
| `date:%d/%m/%Y`, `date:dayfirst` | date format |
| `number`, `multiply:1000` | numeric conversion, scaling (e.g. "80" meaning 80k) |
| `regex:REF-(\d+)` | keep the captured part |
| `map:{"FT":"full_time"}` | value mapping |
| `default:value`, `prefix:x`, `suffix:x`, `replace:a=>b` | defaults and edits |

Dates also accept ISO formats, `3 days ago`, `yesterday`, Unix timestamps and Excel serial numbers.

3. **Validate** — every row is checked. *Errors* (a required field empty or invalid) and *duplicates* are skipped; *warnings* mean an optional value was unusable and dropped (the row is kept). Download the error report as CSV.
4. **Import & process** — runs in the background: rows are stored, then the NLP engine extracts skills, qualifications, experience, salary and location and classifies each job; finally trend snapshots are refreshed.

## Fields
`title, company, description, location_raw, city, region, country, remote_type, employment_type, seniority, posted_at, url, external_id, source_name, salary_raw, salary_min, salary_max, salary_currency, salary_period, experience_raw, skills_raw, category_raw`.
Unmapped columns are preserved in the job's raw record.

## Duplicates
A job is a duplicate if it has the same source + external ID as a stored job, or the same normalised title, company, location and posting date (without a posting date, the URL or the first 500 characters of the description are used instead). Re-importing the same file is therefore safe.

## Undoing an import
Import history → open the batch → **Delete imported jobs** removes exactly the jobs created by that file.
