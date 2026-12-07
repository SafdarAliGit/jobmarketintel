from __future__ import annotations

from ..base import ProviderAdapter, SearchRequest, register


@register
class RemotiveAdapter(ProviderAdapter):
    key = "remotive"
    label = "Remotive (remote jobs, no key)"
    default_endpoint = "https://remotive.com/api/remote-jobs"
    terms_note = ("Public API. Remotive asks clients to fetch at most a few times per day, to credit Remotive as the "
                  "source and to link back to the original posting (URLs are stored with every job).")
    max_requests_per_day = 4

    def search(self, req: SearchRequest):
        with self.client() as c:
            fetched = 0
            for kw in (req.keywords or [""]):
                params = {"limit": min(req.limit, 500)}
                if kw:
                    params["search"] = kw
                data = self.get(c, self.endpoint, params=params).json()
                for r in data.get("jobs", []):
                    yield {"external_id": str(r.get("id")), "title": r.get("title", ""),
                           "company": r.get("company_name", ""), "description": r.get("description", ""),
                           "location_raw": f"Remote - {r.get('candidate_required_location') or 'Worldwide'}",
                           "remote_type": "remote", "posted_at": (r.get("publication_date") or "")[:10],
                           "url": r.get("url", ""), "salary_raw": r.get("salary") or "",
                           "employment_type": r.get("job_type", ""), "skills_raw": r.get("tags") or [],
                           "category_raw": r.get("category", ""), "source_name": "Remotive"}
                    fetched += 1
                    if fetched >= req.limit:
                        return
