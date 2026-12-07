# 02 — Entity Relationship Design

Renders as a diagram in any Mermaid-capable viewer (GitHub, VS Code + Mermaid extension).
All tables carry `created_at` / `updated_at` unless noted. All FKs are indexed.

```mermaid
erDiagram
    ORGANIZATION ||--o{ USER : "employs / enrols"
    ROLE ||--o{ USER : "assigned"
    USER ||--o{ STUDENT_SKILL : "declares"
    SKILL ||--o{ STUDENT_SKILL : ""

    SOURCE ||--o{ JOB : "provides"
    COMPANY ||--o{ JOB : "posts"
    LOCATION ||--o{ JOB : "located in"
    CATEGORY ||--o{ JOB : "primary category"
    CATEGORY ||--o{ CATEGORY : "parent of"
    IMPORT_BATCH ||--o{ JOB : "created"
    IMPORT_BATCH ||--o{ IMPORT_ROW_ERROR : "reports"
    IMPORT_MAPPING ||--o{ IMPORT_BATCH : "used by"
    USER ||--o{ IMPORT_BATCH : "uploaded"

    JOB ||--o{ JOB_SKILL : "requires"
    SKILL ||--o{ JOB_SKILL : "found in"
    SKILL ||--o{ SKILL_ALIAS : "known as"
    CATEGORY ||--o{ SKILL : "default group"
    JOB ||--o{ JOB_QUALIFICATION : "asks for"
    QUALIFICATION ||--o{ JOB_QUALIFICATION : ""
    JOB ||--o| SALARY : "offers"
    SALARY }o--o| CURRENCY_RATE : "converted with (optional)"

    PROCESSING_RUN ||--o{ JOB_SKILL : "produced"
    SKILL ||--o{ SKILL_TREND_SNAPSHOT : ""
    CATEGORY ||--o{ SKILL_TREND_SNAPSHOT : ""
    SKILL ||--o{ SKILL_CANDIDATE : "suggested match"

    AI_PROVIDER_CONFIG ||--o{ PROCESSING_RUN : "used"
    SEARCH_PROVIDER_CONFIG ||--o{ SEARCH_PROFILE : ""
    SEARCH_PROFILE ||--o{ COLLECTION_RUN : "executes"
    COLLECTION_RUN ||--o{ JOB : "collected"
    SOURCE ||--o| SEARCH_PROVIDER_CONFIG : "backed by"

    USER ||--o{ AUDIT_LOG : "acts"
    USER ||--o{ REPORT : "generates"
    USER ||--o{ BACKGROUND_TASK : "requested"

    ORGANIZATION {
        bigint id PK
        string name UK
        string kind "university|company|other"
    }
    ROLE {
        bigint id PK
        string code UK "admin|student|counselor|university"
        string name
        bigint group_id FK "django auth_group"
    }
    USER {
        bigint id PK
        string username UK
        string email
        string password "argon2"
        bigint role_id FK
        bigint organization_id FK "nullable"
        bool is_active
        datetime last_login
    }
    STUDENT_SKILL {
        bigint id PK
        bigint user_id FK
        bigint skill_id FK
        smallint proficiency "1-5"
    }
    SOURCE {
        bigint id PK
        string name UK
        string kind "file_import|search_api|scraper|manual"
        string base_url "nullable"
        text terms_notes "licence / ToS notes"
        bool enabled
    }
    COMPANY {
        bigint id PK
        string name
        string normalized_name UK
    }
    LOCATION {
        bigint id PK
        string country_code "ISO-3166 alpha-2, nullable"
        string country
        string region
        string city
        string remote_type "onsite|hybrid|remote|unknown"
        decimal lat "nullable"
        decimal lon "nullable"
        string normalized_key UK
    }
    CATEGORY {
        bigint id PK
        string name UK
        string slug UK
        bigint parent_id FK "nullable"
        bool is_target "AI, ML, DS, Cloud seeded as target"
        json keywords "rule-classifier seed terms"
        bool active
    }
    JOB {
        bigint id PK
        string title
        string normalized_title "indexed"
        string seniority "intern|junior|mid|senior|lead|principal|unknown"
        text description
        bigint company_id FK
        bigint location_id FK
        bigint source_id FK
        string external_id "nullable; UK with source_id"
        string url
        string employment_type "full_time|part_time|contract|internship|unknown"
        decimal exp_min_years "nullable"
        decimal exp_max_years "nullable"
        date posted_at "indexed, nullable"
        datetime collected_at
        bigint category_id FK "nullable"
        float category_confidence
        string category_method "rule|model|llm|manual"
        string dedupe_hash UK
        bigint duplicate_of_id FK "near-duplicate flag, nullable"
        string nlp_status "pending|done|failed|stale"
        bigint import_batch_id FK "nullable"
        bigint collection_run_id FK "nullable"
        json raw_record "original row/payload"
    }
    SKILL {
        bigint id PK
        string name UK "canonical, e.g. scikit-learn"
        string slug UK
        string kind "language|framework|library|platform|tool|database|concept|soft"
        bigint category_id FK "nullable"
        bool active
    }
    SKILL_ALIAS {
        bigint id PK
        bigint skill_id FK
        string alias UK "case-folded, e.g. sklearn"
        bool case_sensitive "for C, R, Go"
        json context_rules "disambiguation patterns"
    }
    SKILL_CANDIDATE {
        bigint id PK
        string term
        int occurrences
        bigint suggested_skill_id FK "nullable"
        string status "pending|approved|rejected|merged"
    }
    JOB_SKILL {
        bigint id PK
        bigint job_id FK
        bigint skill_id FK
        float confidence
        string method "phrase|pattern|model|llm|manual"
        bool is_required "vs nice-to-have, nullable"
        string evidence "matched text span"
        bigint processing_run_id FK
    }
    QUALIFICATION {
        bigint id PK
        string name UK
        string kind "degree|certification|license"
        string level "bachelor|master|phd|associate|n/a"
    }
    JOB_QUALIFICATION {
        bigint id PK
        bigint job_id FK
        bigint qualification_id FK
        string field_of_study
        bool is_required
        string evidence
    }
    SALARY {
        bigint id PK
        bigint job_id FK "unique"
        decimal min_amount
        decimal max_amount
        string currency "ISO-4217"
        string period "hour|day|month|year|unknown"
        decimal annual_min "only when period known"
        decimal annual_max
        decimal annual_min_base "converted, nullable"
        decimal annual_max_base
        string raw_text
        string method "field|pattern|llm"
    }
    CURRENCY_RATE {
        bigint id PK
        string currency UK
        decimal rate_to_base
        date as_of
        string source "user-entered or provider name"
    }
    SKILL_TREND_SNAPSHOT {
        bigint id PK
        bigint skill_id FK
        bigint category_id FK "nullable = all"
        string granularity "week|month|quarter"
        date period_start
        int job_count
        int total_jobs "denominator n"
        float share
        string country_code "nullable = all"
    }
    IMPORT_MAPPING {
        bigint id PK
        string name UK
        string file_kind "csv|json|xlsx"
        json column_map "target_field -> source column/expression"
        json transforms "trim, date formats, split lists, units"
        json required_fields
        json options "delimiter, encoding, sheet, json_path"
    }
    IMPORT_BATCH {
        bigint id PK
        string original_filename
        string file_sha256 "indexed; warns on re-import"
        string stored_path
        bigint mapping_id FK
        json mapping_snapshot "exact mapping used"
        bigint uploaded_by_id FK
        string status "uploaded|validating|importing|processing|done|failed|cancelled"
        int rows_total
        int rows_imported
        int rows_duplicate
        int rows_error
        datetime started_at
        datetime finished_at
    }
    IMPORT_ROW_ERROR {
        bigint id PK
        bigint batch_id FK
        int row_number
        string field
        string code "missing|type|format|duplicate"
        string message
        json raw_row
    }
    PROCESSING_RUN {
        bigint id PK
        string kind "nlp_extract|classify|trend_snapshot|evaluation"
        string engine "local|ollama|external"
        string model_name
        string engine_version
        bigint ai_provider_id FK "nullable"
        json params
        string status
        int items_total
        int items_ok
        int items_failed
        json metrics "e.g. precision/recall for evaluation"
        bigint triggered_by_id FK
        datetime started_at
        datetime finished_at
    }
    APP_SETTINGS {
        smallint id PK "singleton = 1"
        bool online_mode "default false"
        bool external_ai_enabled "default false"
        bool search_api_enabled "default false"
        bool scraping_enabled "default false"
        bool local_nlp_enabled "default true"
        bool file_import_enabled "default true"
        string base_currency
        json emerging_thresholds
        datetime online_validated_at
    }
    AI_PROVIDER_CONFIG {
        bigint id PK
        string name UK
        string provider "local|ollama|openai_compatible|anthropic|custom"
        string endpoint
        string model
        bytes api_key_encrypted "Fernet, nullable"
        int timeout_s
        int max_rpm
        bool enabled
        bool is_default
        datetime last_validated_at
    }
    SEARCH_PROVIDER_CONFIG {
        bigint id PK
        string name UK
        string adapter "registered adapter key"
        string endpoint
        bytes credentials_encrypted "Fernet JSON"
        int timeout_s
        int max_rpm
        bool respect_robots "always true for scrapers"
        bool enabled
        bigint source_id FK
    }
    SEARCH_PROFILE {
        bigint id PK
        string name
        bigint provider_id FK
        json countries
        json cities
        json category_ids
        json keywords
        date date_from
        date date_to
        int result_limit
        string schedule_cron "nullable"
        bool enabled
    }
    COLLECTION_RUN {
        bigint id PK
        bigint profile_id FK
        string status
        int fetched
        int new_jobs
        int duplicates
        int errors
        json request_log "redacted"
        datetime started_at
        datetime finished_at
    }
    BACKGROUND_TASK {
        bigint id PK
        string kind
        json payload
        string status "queued|running|done|failed|cancelled"
        smallint priority
        smallint attempts
        smallint max_attempts
        datetime run_after
        string locked_by
        datetime lease_until
        int progress "0-100"
        json result
        text error
        bigint requested_by_id FK
    }
    REPORT {
        bigint id PK
        string kind "pdf|csv"
        string report_type "top_skills|trends|skill_gap|salary|location|custom"
        json params
        string file_path
        string file_sha256
        bigint created_by_id FK
    }
    AUDIT_LOG {
        bigint id PK
        datetime ts "indexed, no updated_at"
        bigint actor_id FK "nullable for system"
        string action "indexed"
        string object_type
        string object_id
        string ip
        json changes "redacted diff"
    }
```

## Key constraints and indexes

| Table | Constraint / index | Why |
|---|---|---|
| `job` | `UNIQUE(dedupe_hash)`; `UNIQUE(source_id, external_id) WHERE external_id IS NOT NULL` | Exact duplicate prevention |
| `job` | `INDEX(category_id, posted_at)`, `INDEX(location_id)`, `INDEX(normalized_title)`, `INDEX(nlp_status)` | Dashboard filters, NLP queue |
| `job_skill` | `UNIQUE(job_id, skill_id)`, `INDEX(skill_id, job_id)` | Counting distinct jobs per skill |
| `skill_alias` | `UNIQUE(alias)` (case-folded) | One alias maps to one canonical skill |
| `skill_trend_snapshot` | `UNIQUE(skill_id, category_id, granularity, period_start, country_code)` | Idempotent recompute |
| `background_task` | `INDEX(status, run_after, priority)` | Worker polling |
| `audit_log` | `INDEX(ts)`, `INDEX(actor_id, ts)`, `INDEX(action)` | Admin queries |
| `import_batch` | `INDEX(file_sha256)` | Re-import warning |

## Full-text search
- **SQLite:** an FTS5 virtual table `job_fts(title, description, company)` kept in sync by triggers (created in a migration).
- **PostgreSQL:** `SearchVector` GIN index on the same fields.

The search service picks the implementation by DB vendor, and the API is identical either way.

## Notes on "no fake data"
- Only **reference vocabularies** are seeded: roles, the four target categories with keyword lists, the skill taxonomy with aliases, and the qualification vocabulary. These describe *what to look for*, not market facts.
- `CURRENCY_RATE` is empty until a user enters rates (or online mode fetches them from a configured provider). Without rates, salary analytics group by currency rather than converting.
- Trend snapshots and all dashboard numbers are derived from `job` rows and always carry `total_jobs` (n).
