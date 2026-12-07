"""Loopback HTTP service hosting the NLP engine (python -m ai_engine.server).

Bound to 127.0.0.1 only and protected with a per-install token stored in the
user-only config directory.
"""
from __future__ import annotations

import argparse
import hmac
import json
import logging
import os
import secrets
import signal
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from jmi_shared import netguard
from jmi_shared.config import load_config
from jmi_shared.logging_setup import configure
from jmi_shared.paths import get_paths

from . import ENGINE_VERSION
from .pipeline import Engine

MAX_BODY = 50 * 1024 * 1024
log = logging.getLogger("jmi.nlp.server")


def token_path() -> Path:
    return get_paths().config / "nlp.token"


def get_token() -> str:
    p = token_path()
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as fh:
            fh.write(secrets.token_urlsafe(32))
    return p.read_text().strip()


class Handler(BaseHTTPRequestHandler):
    engine: Engine
    token: str
    started = time.time()
    stats = {"requests": 0, "jobs": 0}
    spacy_ok: bool | None = None

    def log_message(self, fmt, *args):  # route to logging; skip health-check polling noise
        if " /health " in (fmt % args):
            return
        log.info("%s %s", self.address_string(), fmt % args)

    def _send(self, code: int, payload: dict):
        body = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _authorized(self) -> bool:
        return hmac.compare_digest(self.headers.get("X-JMI-Token", ""), self.token)

    def do_GET(self):
        if self.path == "/health":
            self._send(200, {"status": "ok", "engine_version": ENGINE_VERSION, "pid": os.getpid(),
                             "uptime_s": int(time.time() - self.started), "spacy_model": self.engine.spacy_model,
                             "spacy_loaded": Handler.spacy_ok, "stats": self.stats})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        if not self._authorized():
            return self._send(401, {"error": "unauthorized"})
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0 or length > MAX_BODY:
            return self._send(413, {"error": "bad request size"})
        try:
            req = json.loads(self.rfile.read(length))
        except ValueError:
            return self._send(400, {"error": "invalid json"})
        if self.path == "/process":
            jobs = req.get("jobs", [])
            ctx = req.get("context", {})
            if not ctx.get("taxonomy"):
                return self._send(400, {"error": "context.taxonomy required"})
            res = self.engine.process_batch(jobs, ctx)
            Handler.stats["requests"] += 1
            Handler.stats["jobs"] += len(jobs)
            return self._send(200, {"results": res})
        return self._send(404, {"error": "not found"})


def _warm(engine: Engine):
    try:
        from .extractors.location import _spacy
        _spacy(engine.spacy_model)
        Handler.spacy_ok = True
    except Exception:  # noqa: BLE001
        log.exception("spaCy model could not be loaded; location NER disabled")
        Handler.spacy_ok = False


def main(argv=None):
    cfg = load_config()
    ap = argparse.ArgumentParser(description="JMI NLP engine service")
    ap.add_argument("--port", type=int, default=cfg["server"]["nlp_port"])
    args = ap.parse_args(argv)
    configure("nlp")
    netguard.install_socket_guard()
    engine = Engine(cfg["nlp"].get("spacy_model", "en_core_web_sm"))
    Handler.engine = engine
    Handler.token = get_token()
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    srv.daemon_threads = True
    threading.Thread(target=_warm, args=(engine,), daemon=True).start()

    def _stop(*_):
        log.info("shutting down")
        threading.Thread(target=srv.shutdown, daemon=True).start()
    signal.signal(signal.SIGTERM, _stop)
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, _stop)
    log.info("NLP engine listening on 127.0.0.1:%s", args.port)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
