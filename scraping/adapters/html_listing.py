"""Opt-in HTML listing collector (BeautifulSoup) for sites whose terms permit it.

Checks robots.txt for every URL, honours Crawl-delay, rate-limits, identifies itself
honestly, and never attempts to bypass CAPTCHAs, logins or other anti-bot measures.
"""
from __future__ import annotations

from urllib.parse import urljoin

from ..base import CollectionError, ProviderAdapter, RobotsCache, SearchRequest, register

BLOCK_MARKERS = ("captcha", "cf-challenge", "are you a robot", "access denied", "unusual traffic")


@register
class HTMLListingAdapter(ProviderAdapter):
    key = "html_listing"
    label = "HTML listing pages (BeautifulSoup, opt-in)"
    feature = "scraping"
    option_help = {
        "start_urls": "list of listing page URLs ({keyword} placeholder allowed)",
        "item_selector": "CSS selector for one job card",
        "fields": 'object: target field → CSS selector (append "@attr" for attributes, e.g. "a.title@href")',
        "next_selector": "CSS selector of the 'next page' link (optional)",
        "max_pages": "maximum pages per start URL (default 3)",
        "detail_description_selector": "if set, open each job URL and read the description from this selector",
    }
    terms_note = ("Use only on websites whose terms of service allow automated collection. robots.txt is always "
                  "respected; blocked pages, CAPTCHAs or anti-bot challenges stop the run.")

    def validate_config(self):
        p = []
        if not self.options.get("start_urls"):
            p.append("option 'start_urls' is required")
        if not self.options.get("item_selector"):
            p.append("option 'item_selector' is required")
        if "title" not in (self.options.get("fields") or {}):
            p.append("option 'fields' must map at least 'title'")
        return p

    def test_connection(self):
        with self.client() as c:
            robots = RobotsCache(c, "JobMarketIntel")
            for u in self.options.get("start_urls", [])[:1]:
                url = u.format(keyword="data")
                if not robots.allowed(url):
                    raise CollectionError(f"robots.txt disallows {url}")

    @staticmethod
    def _extract(node, selector: str, base: str):
        attr = None
        if "@" in selector:
            selector, attr = selector.rsplit("@", 1)
        el = node.select_one(selector) if selector else node
        if el is None:
            return ""
        if attr:
            val = el.get(attr, "")
            return urljoin(base, val) if attr in ("href", "src") else val
        return el.get_text(" ", strip=True)

    def search(self, req: SearchRequest):
        try:
            from bs4 import BeautifulSoup
        except ImportError as exc:
            raise CollectionError("beautifulsoup4 is not installed (online extra)") from exc
        fields = self.options.get("fields") or {}
        fetched = 0
        with self.client() as c:
            robots = RobotsCache(c, "JobMarketIntel")
            for tpl in self.options.get("start_urls", []):
                for kw in (req.keywords or [""]):
                    url = tpl.format(keyword=kw)
                    for _ in range(int(self.options.get("max_pages", 3))):
                        if not robots.allowed(url):
                            self.log.append({"url": url, "skipped": "disallowed by robots.txt"})
                            break
                        delay = robots.crawl_delay(url)
                        if delay:
                            self.limiter.interval = max(self.limiter.interval, delay)
                        html = self.get(c, url).text
                        if any(m in html[:5000].lower() for m in BLOCK_MARKERS):
                            raise CollectionError(f"{url} presented an anti-bot challenge; stopping (not bypassed)")
                        soup = BeautifulSoup(html, "html.parser")
                        for card in soup.select(self.options["item_selector"]):
                            rec = {t: self._extract(card, sel, url) for t, sel in fields.items()}
                            dsel = self.options.get("detail_description_selector")
                            if dsel and rec.get("url") and robots.allowed(rec["url"]):
                                dsoup = BeautifulSoup(self.get(c, rec["url"]).text, "html.parser")
                                el = dsoup.select_one(dsel)
                                rec["description"] = el.get_text("\n", strip=True) if el else rec.get("description", "")
                            yield rec
                            fetched += 1
                            if fetched >= req.limit:
                                return
                        nxt = self.options.get("next_selector")
                        link = soup.select_one(nxt) if nxt else None
                        if not link or not link.get("href"):
                            break
                        url = urljoin(url, link["href"])
