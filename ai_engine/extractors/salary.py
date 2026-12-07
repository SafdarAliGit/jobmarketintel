from __future__ import annotations

import re

SYMBOLS = {"$": "USD", "US$": "USD", "€": "EUR", "£": "GBP", "₹": "INR", "¥": "JPY", "C$": "CAD", "CA$": "CAD",
           "A$": "AUD", "AU$": "AUD", "NZ$": "NZD", "S$": "SGD", "HK$": "HKD", "R$": "BRL", "₨": "", "Rs": "",
           "Rs.": "", "CHF": "CHF", "kr": "SEK", "zł": "PLN", "₩": "KRW", "₺": "TRY", "AED": "AED"}
CODES = ["USD", "EUR", "GBP", "INR", "CAD", "AUD", "NZD", "SGD", "HKD", "JPY", "CNY", "CHF", "SEK", "NOK", "DKK",
         "PLN", "BRL", "MXN", "ZAR", "PKR", "AED", "SAR", "QAR", "TRY", "KRW", "ILS", "CZK", "HUF", "RON", "EGP",
         "NGN", "KES", "BDT", "LKR", "PHP", "IDR", "MYR", "THB", "VND"]
SYM_RE = "(?<![A-Za-z])(?:" + "|".join(re.escape(s) for s in sorted(SYMBOLS, key=len, reverse=True)) + ")"
CODE_RE = r"\b(?:" + "|".join(CODES) + r")\b"


def _amt(n: int) -> str:
    return (rf"(?P<a{n}>\d{{1,2}}(?:,\d{{2}})+,\d{{3}}|\d{{1,3}}(?:[,.\u202f']\d{{3}})+|\d+(?:\.\d+)?)"
            rf"\s*(?P<k{n}>[kKmM]\b)?")


LAKH_RE = re.compile(r"(?i)(?P<a1>\d+(?:\.\d+)?)\s*(?:(?:-|–|to)\s*(?P<a2>\d+(?:\.\d+)?))?\s*"
                     r"(?:lpa\b|lakhs?\b|lacs?\b|l\.p\.a\.?)(?P<pa>\s*(?:per annum|p\.?a\.?|/yr|per year))?")


RANGE_RE = re.compile(
    rf"(?:(?P<sym1>{SYM_RE})|(?P<code1>{CODE_RE}))?\s*{_amt(1)}\s*(?:-|–|to)\s*"
    rf"(?:(?P<sym2>{SYM_RE})|(?P<code2>{CODE_RE}))?\s*{_amt(2)}(?:\s*(?P<code3>{CODE_RE}))?")
SINGLE_PREFIX_RE = re.compile(rf"(?:(?P<sym1>{SYM_RE})|(?P<code1>{CODE_RE}))\s*{_amt(1)}(?:\s*(?P<code3>{CODE_RE}))?")
SINGLE_SUFFIX_RE = re.compile(rf"{_amt(1)}\s*(?P<code3>{CODE_RE})")
PERIODS = [
    ("hour", re.compile(r"(?i)(per|an|/|a)\s*(hour|hr)\b|hourly|p/?h\b")),
    ("day", re.compile(r"(?i)(per|a|/)\s*day\b|daily|day rate|p/?d\b")),
    ("week", re.compile(r"(?i)(per|a|/)\s*week\b|weekly|p/?w\b")),
    ("month", re.compile(r"(?i)(per|a|/)\s*month\b|monthly|p/?m\b|/mo\b")),
    ("year", re.compile(r"(?i)(per|a|/)\s*(year|annum|yr)\b|annual(ly)?|yearly|p\.?a\.?\b|/yr\b|salary range|base salary")),
]
SALARY_CONTEXT = re.compile(r"(?i)salary|compensation|pay|wage|remuneration|stipend|ctc|package|rate|per\s+(hour|year|month|annum)|"
                            r"/hr|/yr|annual|k\b|base")
ANNUAL_FACTOR = {"hour": 2080, "day": 260, "week": 52, "month": 12, "year": 1}


def _amount(num: str | None, suffix: str | None) -> float | None:
    if not num:
        return None
    s = num.strip()
    if re.fullmatch(r"\d{1,2}(?:,\d{2})+,\d{3}|\d{1,3}(?:[,.\u202f']\d{3})+", s):
        s = re.sub(r"[,.\u202f']", "", s)
    try:
        v = float(s)
    except ValueError:
        return None
    if suffix:
        v *= 1_000 if suffix.lower() == "k" else 1_000_000
    return v


def _period(text: str, lo: float) -> str:
    for name, rx in PERIODS:
        if rx.search(text):
            return name
    return "unknown"


# Order-of-magnitude denomination factors used ONLY to sanity-check extracted numbers
# (never for conversion or statistics).
DENOMINATION = {"JPY": 150, "INR": 85, "PKR": 280, "KRW": 1400, "IDR": 16000, "VND": 25000, "HUF": 380,
                "NGN": 1500, "KES": 130, "BDT": 120, "LKR": 300, "PHP": 58, "THB": 35, "EGP": 50, "CNY": 7,
                "SEK": 10, "NOK": 10, "DKK": 7, "CZK": 23, "ZAR": 18, "MXN": 18, "TRY": 35, "BRL": 5,
                "PLN": 4, "AED": 3.7, "SAR": 3.75, "QAR": 3.6, "ILS": 3.7, "MYR": 4.5, "RON": 4.6, "HKD": 7.8}


def _plausible(v: float, period: str, currency: str | None = None) -> bool:
    bounds = {"hour": (5, 1000), "day": (30, 5000), "week": (100, 20000), "month": (300, 100_000),
              "year": (3000, 3_000_000), "unknown": (300, 3_000_000)}
    lo, hi = bounds[period]
    f = DENOMINATION.get(currency or "", 1)
    return lo * f <= v <= hi * f


def extract_salary(text: str, default_currency: str | None = None) -> dict | None:
    """Find a salary statement. Returns dict(min,max,currency,period,annual_min,annual_max,raw_text) or None."""
    if not text:
        return None
    lm = LAKH_RE.search(text)
    if lm:
        lo = float(lm.group("a1")) * 100_000
        hi = float(lm.group("a2")) * 100_000 if lm.group("a2") else lo
        lo, hi = sorted((lo, hi))
        if 50_000 <= lo <= 50_000_000:
            return {"min": lo, "max": hi, "currency": "INR", "period": "year", "annual_min": lo, "annual_max": hi,
                    "raw_text": lm.group(0).strip()[:300]}
    candidates = []
    for m in RANGE_RE.finditer(text):
        g = m.groupdict()
        a1, a2 = _amount(g["a1"], g["k1"]), _amount(g["a2"], g["k2"])
        if a1 is None or a2 is None:
            continue
        if g["k1"] and not g["k2"] and a2 < 1000:  # "80k-100" => k applies to both
            a2 *= 1000
        if g["k2"] and not g["k1"] and a1 < 1000:  # "80-100k"
            a1 *= 1000
        candidates.append((m, a1, a2, g["sym1"] or g["sym2"], g["code1"] or g["code2"] or g["code3"]))
    if not candidates:
        for rx in (SINGLE_PREFIX_RE, SINGLE_SUFFIX_RE):
            for m in rx.finditer(text):
                g = m.groupdict()
                a = _amount(g["a1"], g["k1"])
                if a is not None:
                    candidates.append((m, a, a, g.get("sym1"), g.get("code1") or g.get("code3")))
    for m, a1, a2, sym, code in candidates:
        ctx = text[max(0, m.start() - 60): m.end() + 40]
        if not SALARY_CONTEXT.search(ctx) and not sym:
            continue
        if not (sym or code or default_currency):
            continue
        currency = code or SYMBOLS.get(sym or "", None) or default_currency or ""
        if sym in ("Rs", "Rs.", "₨") and not code:
            if re.search(r"(?i)pakistan|karachi|lahore|islamabad|rawalpindi|faisalabad|pkr", text):
                currency = "PKR"
            elif re.search(r"(?i)india|bangalore|bengaluru|mumbai|delhi|hyderabad|pune|chennai|inr|lpa|ctc", text):
                currency = "INR"
            elif re.search(r"(?i)sri lanka|colombo|lkr", text):
                currency = "LKR"
            elif re.search(r"(?i)nepal|kathmandu|npr", text):
                currency = "NPR"
            else:
                currency = default_currency or ""
        if sym == "$" and not code:
            if re.search(r"(?i)\bC\$|canad", ctx):
                currency = "CAD"
            elif re.search(r"(?i)\bA\$|austral", ctx):
                currency = "AUD"
        lo, hi = sorted((a1, a2))
        period = _period(text[m.start(): m.end() + 40] + " " + ctx, lo)
        if period == "unknown":
            if lo >= 15000 * DENOMINATION.get(currency or "", 1):
                period = "year"
            elif 10 <= hi <= 300 and re.search(r"(?i)hour|/h", ctx):
                period = "hour"
        if not (_plausible(lo, period, currency) and _plausible(hi, period, currency)) or hi > lo * 5:
            continue
        f = ANNUAL_FACTOR.get(period)
        return {
            "min": lo, "max": hi, "currency": currency, "period": period,
            "annual_min": round(lo * f, 2) if f else None, "annual_max": round(hi * f, 2) if f else None,
            "raw_text": text[m.start(): m.end()].strip()[:300],
        }
    return None


def parse_salary_fields(min_v, max_v, currency, period) -> dict | None:
    """Structured salary values from a source file/API."""
    def num(v):
        if v in (None, ""):
            return None
        try:
            return float(str(v).replace(",", "").strip())
        except ValueError:
            return None
    lo, hi = num(min_v), num(max_v)
    if lo is None and hi is None:
        return None
    lo = lo if lo is not None else hi
    hi = hi if hi is not None else lo
    lo, hi = sorted((lo, hi))
    p = (period or "").strip().lower()
    p = {"yearly": "year", "annual": "year", "annually": "year", "year": "year", "monthly": "month",
         "month": "month", "hourly": "hour", "hour": "hour", "daily": "day", "day": "day", "weekly": "week",
         "week": "week", "y": "year", "m": "month", "h": "hour", "d": "day"}.get(p, "")
    if not p:
        p = "year" if lo >= 15000 else "unknown"
    f = ANNUAL_FACTOR.get(p)
    return {"min": lo, "max": hi, "currency": (currency or "").strip().upper()[:3], "period": p,
            "annual_min": round(lo * f, 2) if f else None, "annual_max": round(hi * f, 2) if f else None,
            "raw_text": f"{min_v} - {max_v} {currency or ''} {period or ''}".strip()[:300]}
