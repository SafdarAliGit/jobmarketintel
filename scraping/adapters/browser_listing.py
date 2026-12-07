"""Opt-in Selenium variant of html_listing for JavaScript-rendered pages (only where terms allow).

The browser is a separate process, so the adapter checks the NetGuard policy itself before
launching and before every navigation. No stealth/evasion options are used.
"""
from __future__ import annotations

import time

from jmi_shared import netguard

from ..base import CollectionError, RobotsCache, SearchRequest, register
from .html_listing import BLOCK_MARKERS, HTMLListingAdapter


@register
class BrowserListingAdapter(HTMLListingAdapter):
    key = "browser_listing"
    label = "JS-rendered listing pages (Selenium, opt-in)"
    option_help = {**HTMLListingAdapter.option_help,
                   "browser": "firefox or chrome (driver must be installed)", "wait_s": "seconds to wait after load"}

    def search(self, req: SearchRequest):
        if not netguard.feature_allowed("scraping"):
            raise netguard.NetworkDisabledError("Web scraping is disabled (offline mode)")
        try:
            from bs4 import BeautifulSoup
            from selenium import webdriver
        except ImportError as exc:
            raise CollectionError("selenium and beautifulsoup4 are required (online extra)") from exc
        browser = self.options.get("browser", "firefox")
        if browser == "chrome":
            opts = webdriver.ChromeOptions()
            opts.add_argument("--headless=new")
            driver = webdriver.Chrome(options=opts)
        else:
            opts = webdriver.FirefoxOptions()
            opts.add_argument("-headless")
            driver = webdriver.Firefox(options=opts)
        fetched = 0
        try:
            with self.client() as c:
                robots = RobotsCache(c, "JobMarketIntel")
                for tpl in self.options.get("start_urls", []):
                    for kw in (req.keywords or [""]):
                        url = tpl.format(keyword=kw)
                        if not netguard.feature_allowed("scraping") or not robots.allowed(url):
                            self.log.append({"url": url, "skipped": "not permitted"})
                            continue
                        self.limiter.wait()
                        driver.get(url)
                        time.sleep(float(self.options.get("wait_s", 3)))
                        html = driver.page_source
                        self.log.append({"url": url, "status": "rendered"})
                        if any(m in html[:5000].lower() for m in BLOCK_MARKERS):
                            raise CollectionError(f"{url} presented an anti-bot challenge; stopping (not bypassed)")
                        soup = BeautifulSoup(html, "html.parser")
                        for card in soup.select(self.options["item_selector"]):
                            yield {t: self._extract(card, sel, url) for t, sel in (self.options.get("fields") or {}).items()}
                            fetched += 1
                            if fetched >= req.limit:
                                return
        finally:
            driver.quit()
