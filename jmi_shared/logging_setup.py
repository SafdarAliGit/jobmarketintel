"""JSON logging with secret redaction."""
from __future__ import annotations

import json
import logging
import os
import logging.handlers
import re
import time

from .paths import get_paths

_PATTERNS = [
    (re.compile(r"(?i)(authorization['\"]?\s*[:=]\s*['\"]?)(bearer\s+)?[^\s'\",}]+"), r"\1\2[REDACTED]"),
    (re.compile(r"(?i)((?:api[_-]?key|app[_-]?key|secret|token|password|passwd|x-api-key)['\"]?\s*[:=]\s*['\"]?)[^\s'\"&,}]+"),
     r"\1[REDACTED]"),
    (re.compile(r"(?i)([?&](?:app_key|api_key|key|token|access_token)=)[^&\s]+"), r"\1[REDACTED]"),
    (re.compile(r"sk-[A-Za-z0-9_\-]{12,}"), "[REDACTED]"),
]


def redact(text: str) -> str:
    for pat, repl in _PATTERNS:
        text = pat.sub(repl, text)
    return text


class RedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        try:
            msg = record.getMessage()
        except Exception:  # pragma: no cover
            return True
        record.msg, record.args = redact(msg), ()
        return True


class JsonFormatter(logging.Formatter):
    def __init__(self, service: str):
        super().__init__()
        self.service = service

    def format(self, record: logging.LogRecord) -> str:
        data = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(record.created)),
            "level": record.levelname,
            "service": self.service,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        if record.exc_info:
            data["exc"] = redact(self.formatException(record.exc_info))
        return json.dumps(data, ensure_ascii=False)


def configure(service: str, level: int = logging.INFO, console: bool | None = None) -> logging.Logger:
    if console is None:  # under the Control Board stdout goes to *.out.log; avoid duplicating the JSON log
        console = not os.environ.get("JMI_SUPERVISED")
    paths = get_paths().ensure()
    root = logging.getLogger()
    root.setLevel(level)
    for h in list(root.handlers):
        if getattr(h, "_jmi", False):
            root.removeHandler(h)
    fh = logging.handlers.RotatingFileHandler(paths.logs / f"{service}.log", maxBytes=5_000_000,
                                              backupCount=10, encoding="utf-8")
    fh.setFormatter(JsonFormatter(service))
    handlers = [fh]
    if console:
        ch = logging.StreamHandler()
        ch.setFormatter(logging.Formatter(f"%(asctime)s {service} %(levelname)s %(message)s", "%H:%M:%S"))
        handlers.append(ch)
    for h in handlers:
        h._jmi = True
        h.addFilter(RedactingFilter())
        root.addHandler(h)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    return logging.getLogger(service)


def django_logging_dict(service: str = "web") -> dict:
    logs = get_paths().ensure().logs
    return {
        "version": 1,
        "disable_existing_loggers": False,
        "filters": {"redact": {"()": "jmi_shared.logging_setup.RedactingFilter"}},
        "formatters": {
            "json": {"()": "jmi_shared.logging_setup.JsonFormatter", "service": service},
            "plain": {"format": f"%(asctime)s {service} %(levelname)s %(message)s", "datefmt": "%H:%M:%S"},
        },
        "handlers": {
            "file": {"class": "logging.handlers.RotatingFileHandler", "filename": str(logs / f"{service}.log"),
                     "maxBytes": 5_000_000, "backupCount": 10, "encoding": "utf-8",
                     "formatter": "json", "filters": ["redact"]},
            "console": {"class": "logging.StreamHandler", "formatter": "plain", "filters": ["redact"]},
        },
        "root": {"handlers": ["file"] if os.environ.get("JMI_SUPERVISED") else ["file", "console"], "level": "INFO"},
        "loggers": {"django.db.backends": {"level": "WARNING"}, "httpx": {"level": "WARNING"}, "httpcore": {"level": "WARNING"}},
    }
