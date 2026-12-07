from __future__ import annotations

import threading
import time
import urllib.robotparser
from dataclasses import dataclass, field
from typing import Iterator
from urllib.parse import urljoin, urlparse

from jmi_shared import netguard

REGISTRY: dict[str, type["ProviderAdapter"]] = {}


def register(cls):
    REGISTRY[cls.key] = cls
    return cls


class CollectionError(RuntimeError):
    pass


class RateLimiter:
    """Minimum interval between requests per adapter instance (from max requests/minute)."""

    def __init__(self, max_rpm: int):
        self.interval = 60.0 / max(1, max_rpm)
        self._last = 0.0
        self._lock = threading.Lock()

    def wait(self):
        with self._lock:
            delta = time.monotonic() - self._last
            if delta < self.interval:
                time.sleep(self.interval - delta)
            self._last = time.monotonic()


class RobotsCache:
    def __init__(self, client, user_agent: str):
        self.client, self.ua = client, user_agent
        self._cache: dict[str, urllib.robotparser.RobotFileParser] = {}

    def allowed(self, url: str) -> bool:
        p = urlparse(url)
        base = f"{p.scheme}://{p.netloc}"
        if base not in self._cache:
            rp = urllib.robotparser.RobotFileParser()
            try:
                r = self.client.get(urljoin(base, "/robots.txt"))
                if r.status_code in (401, 403):
                    rp.disallow_all = True
                elif r.status_code >= 400:
                    rp.allow_all = True
                else:
                    rp.parse(r.text.splitlines())
            except netguard.NetworkDisabledError:
                raise
            except Exception:  # noqa: BLE001 - unreachable robots.txt: be conservative
                rp.disallow_all = True
            self._cache[base] = rp
        return self._cache[base].can_fetch(self.ua, url)

    def crawl_delay(self, url: str) -> float | None:
        p = urlparse(url)
        rp = self._cache.get(f"{p.scheme}://{p.netloc}")
        d = rp.crawl_delay(self.ua) if rp else None
        return float(d) if d else None


@dataclass
class SearchRequest:
    keywords: list[str] = field(default_factory=list)
    countries: list[str] = field(default_factory=list)
    cities: list[str] = field(default_factory=list)
    date_from: str | None = None
    date_to: str | None = None
    max_days_old: int | None = None
    limit: int = 100


class ProviderAdapter:
    key = ""
    label = ""
    feature = "search_api"           # search_api | scraping
    default_endpoint = ""
    required_credentials: tuple[str, ...] = ()
    credential_help: dict[str, str] = {}
    option_help: dict[str, str] = {}
    terms_note = ""
    max_requests_per_day: int | None = None

    def __init__(self, endpoint: str, credentials: dict, options: dict, timeout_s: int = 30, max_rpm: int = 10):
        self.endpoint = (endpoint or self.default_endpoint).rstrip("/")
        self.creds = credentials or {}
        self.options = options or {}
        self.timeout = timeout_s
        self.limiter = RateLimiter(max_rpm)
        self.log: list[dict] = []

    def client(self):
        return netguard.client(self.feature, timeout=self.timeout)

    def get(self, client, url, **kw):
        self.limiter.wait()
        t0 = time.monotonic()
        r = client.get(url, **kw)
        from jmi_shared.logging_setup import redact
        self.log.append({"url": redact(str(r.request.url))[:300], "status": r.status_code,
                         "ms": int(1000 * (time.monotonic() - t0))})
        if r.status_code == 429:
            raise CollectionError("provider rate limit reached (HTTP 429); try again later")
        if r.status_code >= 400:
            raise CollectionError(f"provider returned HTTP {r.status_code}: {r.text[:200]}")
        return r

    def validate_config(self) -> list[str]:
        problems = [f"credential '{c}' is required" for c in self.required_credentials if not self.creds.get(c)]
        if not self.endpoint:
            problems.append("endpoint is required")
        elif not self.endpoint.startswith("https://") and not netguard.is_loopback_host(urlparse(self.endpoint).hostname):
            problems.append("endpoint must use HTTPS")
        return problems

    def test_connection(self) -> None:
        """Perform one minimal live request (used by online validation)."""
        req = SearchRequest(keywords=["data"], limit=1)
        next(iter(self.search(req)), None)

    def search(self, req: SearchRequest) -> Iterator[dict]:
        raise NotImplementedError


def adapter_catalog() -> list[dict]:
    from . import adapters  # noqa: F401 - registers adapters
    return [{"key": c.key, "label": c.label, "feature": c.feature, "default_endpoint": c.default_endpoint,
             "required_credentials": list(c.required_credentials), "credential_help": c.credential_help,
             "option_help": c.option_help, "terms_note": c.terms_note,
             "max_requests_per_day": c.max_requests_per_day} for c in REGISTRY.values()]


def get_adapter(key: str) -> type[ProviderAdapter]:
    from . import adapters  # noqa: F401
    if key not in REGISTRY:
        raise CollectionError(f"unknown adapter '{key}'")
    return REGISTRY[key]
