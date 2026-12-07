"""Configurable adapter for any JSON job API (no code changes needed for new providers)."""
from __future__ import annotations

import re

from ..base import CollectionError, ProviderAdapter, SearchRequest, register


def _path(obj, path: str):
    for part in [p for p in path.split(".") if p]:
        if isinstance(obj, list):
            try:
                obj = obj[int(part)]
            except (ValueError, IndexError):
                return None
        elif isinstance(obj, dict):
            obj = obj.get(part)
        else:
            return None
    return obj


@register
class GenericJSONAdapter(ProviderAdapter):
    key = "generic_json"
    label = "Generic JSON API (configurable)"
    option_help = {
        "url_template": "e.g. https://api.example.com/jobs?q={keyword}&country={country}&page={page}&size={limit}",
        "results_path": "dot path to the list of jobs, e.g. data.results",
        "field_map": 'JSON object: target field → dot path, e.g. {"title": "title", "company": "employer.name"}',
        "headers": 'JSON object of headers; {api_key} placeholders are filled from credentials',
        "max_pages": "maximum pages per keyword (default 5)",
        "page_start": "first page number (default 1)",
    }
    terms_note = "Only use with APIs whose terms permit automated access."

    def validate_config(self):
        p = super().validate_config()
        if not self.options.get("url_template"):
            p.append("option 'url_template' is required")
        elif not str(self.options["url_template"]).startswith("https://"):
            p.append("url_template must use HTTPS")
        if not isinstance(self.options.get("field_map"), dict) or "title" not in self.options.get("field_map", {}):
            p.append("option 'field_map' must be an object that maps at least 'title'")
        return p

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        if not self.endpoint and self.options.get("url_template"):
            m = re.match(r"(https?://[^/]+)", self.options["url_template"])
            self.endpoint = m.group(1) if m else ""

    def search(self, req: SearchRequest):
        tpl = self.options.get("url_template")
        fmap = self.options.get("field_map") or {}
        if not tpl or "title" not in fmap:
            raise CollectionError("generic_json adapter is not configured")
        headers = {k: str(v).format(**self.creds) for k, v in (self.options.get("headers") or {}).items()}
        fetched = 0
        start = int(self.options.get("page_start", 1))
        with self.client() as c:
            for kw in (req.keywords or [""]):
                for page in range(start, start + int(self.options.get("max_pages", 5))):
                    url = tpl.format(keyword=kw, country=(req.countries or [""])[0], city=(req.cities or [""])[0],
                                     page=page, limit=min(req.limit, 100), **self.creds)
                    data = self.get(c, url, headers=headers).json()
                    rows = _path(data, self.options.get("results_path", "")) if self.options.get("results_path") else data
                    if not isinstance(rows, list) or not rows:
                        break
                    for r in rows:
                        rec = {t: _path(r, p) for t, p in fmap.items()}
                        rec = {k: ("" if v is None else v) for k, v in rec.items()}
                        if isinstance(rec.get("skills_raw"), str):
                            rec["skills_raw"] = [s.strip() for s in rec["skills_raw"].split(",") if s.strip()]
                        yield rec
                        fetched += 1
                        if fetched >= req.limit:
                            return
