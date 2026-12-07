"""Optional Scrapy spider mirroring the html_listing adapter for large permitted crawls.

Run (developer/advanced use):  scrapy runspider scraping/spiders/configurable_spider.py -a config=cfg.json -O out.jsonl
The NetGuard socket guard is installed at import, so the spider cannot run while scraping is disabled.
"""
import json

from jmi_shared import netguard

netguard.install_socket_guard()

try:
    import scrapy
except ImportError as exc:  # pragma: no cover
    raise SystemExit("Scrapy is not installed (pip install jobmarketintel[online])") from exc


class ConfigurableJobSpider(scrapy.Spider):
    name = "jmi_listing"
    custom_settings = {"ROBOTSTXT_OBEY": True, "AUTOTHROTTLE_ENABLED": True, "DOWNLOAD_DELAY": 2.0,
                       "CONCURRENT_REQUESTS_PER_DOMAIN": 1, "USER_AGENT": "JobMarketIntel (+offline-first desktop app)"}

    def __init__(self, config=None, *a, **kw):
        super().__init__(*a, **kw)
        with open(config, encoding="utf-8") as fh:
            self.cfg = json.load(fh)
        if not netguard.feature_allowed("scraping"):
            raise SystemExit("Web scraping is disabled in JMI settings (offline mode)")
        self.start_urls = self.cfg["start_urls"]

    def parse(self, response):
        for card in response.css(self.cfg["item_selector"]):
            rec = {}
            for field, sel in self.cfg["fields"].items():
                css, _, attr = sel.partition("@")
                q = card.css(f"{css}::attr({attr})" if attr else f"{css} *::text")
                rec[field] = response.urljoin(q.get("")) if attr == "href" else " ".join(q.getall()).strip()
            yield rec
        nxt = self.cfg.get("next_selector")
        if nxt:
            href = response.css(f"{nxt}::attr(href)").get()
            if href:
                yield response.follow(href, self.parse)
