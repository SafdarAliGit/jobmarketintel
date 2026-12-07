from __future__ import annotations

import html
import re
import unicodedata
from html.parser import HTMLParser

_BLOCK_TAGS = {"p", "div", "br", "li", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "section", "article"}


class _Stripper(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._skip += 1
        elif tag in _BLOCK_TAGS:
            self.parts.append("\n")
        if tag == "li":
            self.parts.append("• ")

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self._skip:
            self._skip -= 1
        elif tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


_TAG_RE = re.compile(r"<[a-zA-Z/!][^>]*>")


def strip_html(text: str) -> str:
    if not text:
        return ""
    if not _TAG_RE.search(text):
        return html.unescape(text)
    p = _Stripper()
    try:
        p.feed(text)
        p.close()
        return "".join(p.parts)
    except Exception:  # noqa: BLE001 - malformed html: fall back to regex
        return html.unescape(_TAG_RE.sub(" ", text))


_WS = re.compile(r"[ \t  -​]+")
_NL = re.compile(r"\n\s*\n+")


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("–", "-").replace("—", "-").replace("’", "'").replace("‘", "'")
    text = _WS.sub(" ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = _NL.sub("\n\n", text)
    return text.strip()


def clean(text: str) -> str:
    return normalize_text(strip_html(text or ""))


_SENT_SPLIT = re.compile(r"(?<=[.!?;])\s+(?=[A-Z(•\-])|\n+|•")


def sentences(text: str) -> list[tuple[int, int]]:
    """Return (start, end) spans of sentence-like segments (lines, bullets, sentences)."""
    spans, start = [], 0
    for m in _SENT_SPLIT.finditer(text):
        if m.start() > start:
            spans.append((start, m.start()))
        start = m.end()
    if start < len(text):
        spans.append((start, len(text)))
    return spans


def tokens(text: str) -> list[str]:
    """Lower-cased word tokens suitable for TF-IDF (keeps c++, c#, .net, node.js)."""
    return re.findall(r"[a-z0-9][a-z0-9+#.\-/]*[a-z0-9+#]|[a-z0-9]", (text or "").lower())
