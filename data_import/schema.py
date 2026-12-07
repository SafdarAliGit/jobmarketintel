"""Target schema for imported jobs. Source files are mapped onto these fields."""
from __future__ import annotations

# type: str | text | date | number | list | url | enum
TARGET_FIELDS: dict[str, dict] = {
    "title": {"type": "str", "label": "Job title", "max": 300,
              "synonyms": ["job title", "title", "position", "role", "job name", "designation", "job_title", "jobtitle"]},
    "company": {"type": "str", "label": "Company", "max": 255,
                "synonyms": ["company", "employer", "organization", "organisation", "company name", "hiring company",
                             "company_name", "firm"]},
    "description": {"type": "text", "label": "Description",
                    "synonyms": ["description", "job description", "details", "summary", "job details", "body",
                                 "responsibilities", "job_description", "content", "text"]},
    "location_raw": {"type": "str", "label": "Location (free text)", "max": 300,
                     "synonyms": ["location", "job location", "place", "address", "work location", "job_location"]},
    "city": {"type": "str", "label": "City", "max": 120, "synonyms": ["city", "town", "job city"]},
    "region": {"type": "str", "label": "State / Region", "max": 100,
               "synonyms": ["state", "region", "province", "county"]},
    "country": {"type": "str", "label": "Country", "max": 100, "synonyms": ["country", "nation", "country code"]},
    "remote_type": {"type": "enum", "label": "Remote / hybrid / onsite",
                    "choices": ["remote", "hybrid", "onsite", "unknown"],
                    "synonyms": ["remote", "work type", "workplace type", "work mode", "remote type", "work model"]},
    "employment_type": {"type": "enum", "label": "Employment type",
                        "choices": ["full_time", "part_time", "contract", "internship", "temporary", "unknown"],
                        "synonyms": ["employment type", "job type", "contract type", "type", "schedule"]},
    "seniority": {"type": "enum", "label": "Seniority",
                  "choices": ["intern", "junior", "mid", "senior", "lead", "principal", "unknown"],
                  "synonyms": ["seniority", "level", "experience level", "career level"]},
    "posted_at": {"type": "date", "label": "Posted date",
                  "synonyms": ["posted", "date posted", "posting date", "published", "date", "created", "post date",
                               "posted_at", "publication date", "listed date"]},
    "url": {"type": "url", "label": "Job URL", "max": 1000,
            "synonyms": ["url", "link", "job url", "apply url", "job link", "posting url"]},
    "external_id": {"type": "str", "label": "External / source ID", "max": 200,
                    "synonyms": ["id", "job id", "external id", "reference", "ref", "job_id", "posting id", "req id"]},
    "source_name": {"type": "str", "label": "Source / job board", "max": 150,
                    "synonyms": ["source", "site", "job board", "platform", "portal"]},
    "salary_raw": {"type": "str", "label": "Salary (free text)", "max": 300,
                   "synonyms": ["salary", "pay", "compensation", "salary range", "wage", "remuneration"]},
    "salary_min": {"type": "number", "label": "Salary minimum",
                   "synonyms": ["salary min", "min salary", "minimum salary", "salary_from", "salary from", "pay min"]},
    "salary_max": {"type": "number", "label": "Salary maximum",
                   "synonyms": ["salary max", "max salary", "maximum salary", "salary_to", "salary to", "pay max"]},
    "salary_currency": {"type": "str", "label": "Salary currency", "max": 3,
                        "synonyms": ["currency", "salary currency", "pay currency"]},
    "salary_period": {"type": "str", "label": "Salary period", "max": 20,
                      "synonyms": ["salary period", "pay period", "salary interval", "per", "salary unit"]},
    "experience_raw": {"type": "str", "label": "Experience (free text)", "max": 200,
                       "synonyms": ["experience", "years of experience", "required experience", "exp"]},
    "skills_raw": {"type": "list", "label": "Skills listed by source",
                   "synonyms": ["skills", "tags", "technologies", "tech stack", "keywords", "required skills", "stack"]},
    "category_raw": {"type": "str", "label": "Category (from source)", "max": 120,
                     "synonyms": ["category", "job category", "industry", "field", "domain", "sector", "function"]},
}

DEFAULT_REQUIRED = ["title"]


def field_names() -> list[str]:
    return list(TARGET_FIELDS)
