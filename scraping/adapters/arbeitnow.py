from __future__ import annotations

from datetime import datetime, timezone

from ..base import ProviderAdapter, SearchRequest, register


@register
class ArbeitnowAdapter(ProviderAdapter):
    key = "arbeitnow"
    label = "Arbeitnow job board API (no key)"
    default_endpoint = "https://www.arbeitnow.com/api/job-board-api"
    terms_note = "Free public job-board API (mostly Europe/Germany). Keywords are filtered locally."

    def search(self, req: SearchRequest):
        kws = [k.lower() for k in req.keywords]
        fetched, page = 0, 1
        with self.client() as c:
            while fetched < req.limit and page <= int(self.options.get("max_pages", 10)):
                data = self.get(c, self.endpoint, params={"page": page}).json()
                rows = data.get("data", [])
                if not rows:
                    break
                for r in rows:
                    blob = f"{r.get('title', '')} {' '.join(r.get('tags') or [])} {r.get('description', '')}".lower()
                    if kws and not any(k in blob for k in kws):
                        continue
                    ts = r.get("created_at")
                    posted = datetime.fromtimestamp(ts, tz=timezone.utc).date().isoformat() if isinstance(ts, (int, float)) else ""
                    yield {"external_id": r.get("slug", ""), "title": r.get("title", ""),
                           "company": r.get("company_name", ""), "description": r.get("description", ""),
                           "location_raw": r.get("location", ""), "remote_type": "remote" if r.get("remote") else "",
                           "posted_at": posted, "url": r.get("url", ""), "skills_raw": r.get("tags") or [],
                           "employment_type": "; ".join(r.get("job_types") or []), "source_name": "Arbeitnow"}
                    fetched += 1
                    if fetched >= req.limit:
                        return
                page += 1
