"""Minimal 5-field cron matcher (minute hour day-of-month month day-of-week)."""
from datetime import datetime


def _parse_field(expr: str, lo: int, hi: int) -> set[int]:
    values: set[int] = set()
    for part in expr.split(","):
        step = 1
        if "/" in part:
            part, s = part.split("/", 1)
            step = int(s)
            if step <= 0:
                raise ValueError("step must be positive")
        if part in ("*", ""):
            start, end = lo, hi
        elif "-" in part:
            a, b = part.split("-", 1)
            start, end = int(a), int(b)
        else:
            start = end = int(part)
        if start < lo or end > hi or start > end:
            raise ValueError(f"cron value out of range: {part}")
        values.update(range(start, end + 1, step))
    return values


def parse(expr: str):
    fields = expr.split()
    if len(fields) != 5:
        raise ValueError("cron expression must have 5 fields")
    minute, hour, dom, month, dow = fields
    dows = _parse_field(dow.replace("7", "0"), 0, 6)
    return (_parse_field(minute, 0, 59), _parse_field(hour, 0, 23), _parse_field(dom, 1, 31),
            _parse_field(month, 1, 12), dows, dom != "*", dow != "*")


def matches(expr: str, when: datetime) -> bool:
    mi, hr, dom, mon, dow, dom_r, dow_r = parse(expr)
    if when.minute not in mi or when.hour not in hr or when.month not in mon:
        return False
    cron_dow = (when.weekday() + 1) % 7  # Monday=1 ... Sunday=0
    if dom_r and dow_r:
        return when.day in dom or cron_dow in dow
    return when.day in dom and cron_dow in dow


def is_valid(expr: str) -> bool:
    try:
        parse(expr)
        return True
    except (ValueError, TypeError):
        return False
