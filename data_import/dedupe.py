from __future__ import annotations

import hashlib
import re


def _n(s) -> str:
    return re.sub(r"[^a-z0-9+#]+", " ", str(s or "").lower()).strip()


def dedupe_hash(title: str, company_norm: str, location_key: str, posted: str | None,
                url: str | None = None, description: str | None = None) -> str:
    """Stable identity for exact-duplicate detection.

    Without a posting date, a hash of the first 500 description characters (or URL) is
    used so distinct postings with identical title/company/location are not collapsed.
    """
    disc = posted or ""
    if not disc:
        disc = _n(url) or hashlib.sha1(_n(description)[:500].encode()).hexdigest()[:12]
    key = "|".join([_n(title), _n(company_norm), _n(location_key), disc])
    return hashlib.sha256(key.encode()).hexdigest()


def text_fingerprint(text: str) -> str:
    return hashlib.sha1(_n(text)[:2000].encode()).hexdigest()
