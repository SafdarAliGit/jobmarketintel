from __future__ import annotations

from ..base import ProviderAdapter, SearchRequest, register

SUPPORTED = {"gb", "us", "at", "au", "be", "br", "ca", "ch", "de", "es", "fr", "in", "it", "mx", "nl", "nz", "pl",
             "sg", "za"}


@register
class AdzunaAdapter(ProviderAdapter):
    key = "adzuna"
    label = "Adzuna Jobs API"
    default_endpoint = "https://api.adzuna.com/v1/api/jobs"
    required_credentials = ("app_id", "app_key")
    credential_help = {"app_id": "Adzuna application ID (developer.adzuna.com)", "app_key": "Adzuna application key"}
    terms_note = ("Requires a free Adzuna developer account. Respect Adzuna's API terms and attribution requirements. "
                  "Predicted salaries (salary_is_predicted=1) are discarded — only advertised salaries are stored.")

    def search(self, req: SearchRequest):
        countries = [c.lower() for c in (req.countries or ["gb"])]
        per_page = min(50, max(1, req.limit))
        fetched = 0
        with self.client() as c:
            for cc in countries:
                if cc not in SUPPORTED:
                    self.log.append({"warning": f"Adzuna does not support country '{cc}'"})
                    continue
                for kw in (req.keywords or [""]):
                    page = 1
                    while fetched < req.limit:
                        params = {"app_id": self.creds["app_id"], "app_key": self.creds["app_key"],
                                  "results_per_page": per_page, "content-type": "application/json"}
                        if kw:
                            params["what"] = kw
                        if req.cities:
                            params["where"] = req.cities[0]
                        if req.max_days_old:
                            params["max_days_old"] = req.max_days_old
                        data = self.get(c, f"{self.endpoint}/{cc}/search/{page}", params=params).json()
                        results = data.get("results", [])
                        if not results:
                            break
                        for r in results:
                            area = (r.get("location") or {}).get("area") or []
                            predicted = str(r.get("salary_is_predicted", "0")) == "1"
                            yield {
                                "external_id": str(r.get("id")), "title": r.get("title", ""),
                                "company": (r.get("company") or {}).get("display_name", ""),
                                "description": r.get("description", ""),
                                "location_raw": (r.get("location") or {}).get("display_name", ""),
                                "city": area[-1] if len(area) >= 3 else "", "region": area[1] if len(area) >= 2 else "",
                                "country": cc.upper() if cc != "gb" else "GB",
                                "posted_at": (r.get("created") or "")[:10], "url": r.get("redirect_url", ""),
                                "salary_min": None if predicted else r.get("salary_min"),
                                "salary_max": None if predicted else r.get("salary_max"),
                                "salary_period": "year" if not predicted and r.get("salary_min") else "",
                                "employment_type": r.get("contract_time") or r.get("contract_type") or "",
                                "category_raw": (r.get("category") or {}).get("label", ""),
                            }
                            fetched += 1
                            if fetched >= req.limit:
                                return
                        page += 1
