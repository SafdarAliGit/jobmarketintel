from __future__ import annotations

from ..base import ProviderAdapter, SearchRequest, register


@register
class USAJobsAdapter(ProviderAdapter):
    key = "usajobs"
    label = "USAJOBS (US federal jobs)"
    default_endpoint = "https://data.usajobs.gov/api/search"
    required_credentials = ("api_key", "user_agent_email")
    credential_help = {"api_key": "Authorization-Key from developer.usajobs.gov",
                       "user_agent_email": "The e-mail address registered for the key (sent as User-Agent, as USAJOBS requires)"}
    terms_note = "Free API key required. Only US federal positions."

    def search(self, req: SearchRequest):
        headers = {"Host": "data.usajobs.gov", "User-Agent": self.creds["user_agent_email"],
                   "Authorization-Key": self.creds["api_key"]}
        per_page = min(500, max(1, req.limit))
        fetched = 0
        with self.client() as c:
            for kw in (req.keywords or [""]):
                page = 1
                while fetched < req.limit:
                    params = {"ResultsPerPage": per_page, "Page": page}
                    if kw:
                        params["Keyword"] = kw
                    if req.cities:
                        params["LocationName"] = req.cities[0]
                    if req.max_days_old:
                        params["DatePosted"] = min(60, req.max_days_old)
                    data = self.get(c, self.endpoint, params=params, headers=headers).json()
                    items = (data.get("SearchResult") or {}).get("SearchResultItems") or []
                    if not items:
                        break
                    for it in items:
                        d = it.get("MatchedObjectDescriptor", {})
                        rem = (d.get("PositionRemuneration") or [{}])[0]
                        period = {"PA": "year", "PH": "hour", "PD": "day", "PW": "week", "PM": "month"}.get(
                            rem.get("RateIntervalCode", ""), "")
                        loc = (d.get("PositionLocation") or [{}])[0]
                        details = (d.get("UserArea") or {}).get("Details") or {}
                        yield {
                            "external_id": str(d.get("PositionID") or it.get("MatchedObjectId")),
                            "title": d.get("PositionTitle", ""), "company": d.get("OrganizationName", ""),
                            "description": "\n\n".join(x for x in (details.get("JobSummary"), d.get("QualificationSummary"),
                                                                   " ".join(details.get("MajorDuties") or [])) if x),
                            "location_raw": d.get("PositionLocationDisplay", ""), "city": loc.get("CityName", "").split(",")[0],
                            "region": loc.get("CountrySubDivisionCode", ""), "country": "US",
                            "posted_at": (d.get("PublicationStartDate") or "")[:10], "url": d.get("PositionURI", ""),
                            "salary_min": rem.get("MinimumRange"), "salary_max": rem.get("MaximumRange"),
                            "salary_currency": "USD", "salary_period": period,
                            "employment_type": ((d.get("PositionSchedule") or [{}])[0]).get("Name", ""),
                        }
                        fetched += 1
                        if fetched >= req.limit:
                            return
                    page += 1
