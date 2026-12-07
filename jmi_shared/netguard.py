"""NetGuard — the single gate for outbound network traffic.

Policy is stored in ``run/netpolicy.json`` (written by the backend whenever
AppSettings change) so every process — Django or not — sees the same policy.
Missing/corrupt policy file ⇒ fully offline.

Two layers:
  1. ``client(feature)``: an httpx.Client that refuses requests unless the
     feature is enabled (loopback hosts are always allowed).
  2. ``install_socket_guard()``: patches socket connect/getaddrinfo so that even
     libraries that bypass ``client`` cannot reach non-loopback hosts while the
     relevant policy is off.
"""
from __future__ import annotations

import contextlib
import ipaddress
import json
import os
import socket
import threading
import time
from pathlib import Path
from typing import Iterable
from urllib.parse import urlparse

from .paths import get_paths

FEATURES = ("external_ai", "search_api", "scraping", "updates")


class NetworkDisabledError(ConnectionRefusedError):
    """Raised when an outbound connection is blocked by offline policy."""


_local = threading.local()
_cache: dict = {"mtime": None, "checked": 0.0, "policy": None}
_extra_allowed_hosts: set[str] = set()
_guard_installed = False
_strict = False


def _default_policy() -> dict:
    return {"online_mode": False, "features": {f: False for f in FEATURES}}


def write_policy(online_mode: bool, features: dict[str, bool], path: Path | None = None) -> None:
    path = path or get_paths().netpolicy_file
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {"online_mode": bool(online_mode),
            "features": {f: bool(features.get(f, False)) for f in FEATURES},
            "written_at": time.time()}
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data))
    os.replace(tmp, path)
    _cache["mtime"] = None  # force reload


def current_policy() -> dict:
    now = time.monotonic()
    if _cache["policy"] is not None and now - _cache["checked"] < 1.0:
        return _cache["policy"]
    path = get_paths().netpolicy_file
    try:
        mtime = path.stat().st_mtime
        if mtime != _cache["mtime"]:
            data = json.loads(path.read_text())
            pol = _default_policy()
            pol["online_mode"] = bool(data.get("online_mode"))
            pol["features"].update({k: bool(v) for k, v in data.get("features", {}).items() if k in FEATURES})
            _cache.update(policy=pol, mtime=mtime)
    except (OSError, ValueError):
        _cache.update(policy=_default_policy(), mtime=None)
    _cache["checked"] = now
    return _cache["policy"]


def feature_allowed(feature: str) -> bool:
    if feature in getattr(_local, "overrides", set()):
        return True
    pol = current_policy()
    return pol["online_mode"] and pol["features"].get(feature, False)


def any_external_allowed() -> bool:
    if getattr(_local, "overrides", None):
        return True
    pol = current_policy()
    return pol["online_mode"] and any(pol["features"].values())


@contextlib.contextmanager
def temporarily_allow(*features: str):
    """Explicit, thread-local permission (used only for admin-triggered validation)."""
    prev = set(getattr(_local, "overrides", set()))
    _local.overrides = prev | set(features)
    try:
        yield
    finally:
        _local.overrides = prev


def is_loopback_host(host: str | None) -> bool:
    if not host:
        return False
    h = host.strip("[]").lower()
    if h in ("localhost", "localhost.localdomain") or h.endswith(".localhost"):
        return True
    try:
        return ipaddress.ip_address(h).is_loopback
    except ValueError:
        return False


def allow_hosts(hosts: Iterable[str]) -> None:
    """Hosts always permitted (e.g. a LAN PostgreSQL server explicitly configured)."""
    _extra_allowed_hosts.update(h.lower() for h in hosts if h)


def host_permitted(host: str | None) -> bool:
    if host is None:
        return True
    if is_loopback_host(host) or host.lower() in _extra_allowed_hosts:
        return True
    if _strict:
        return False
    return any_external_allowed()


def check_url(url: str, feature: str) -> None:
    host = urlparse(url).hostname
    if is_loopback_host(host) or (host or "").lower() in _extra_allowed_hosts:
        return
    if _strict or not feature_allowed(feature):
        raise NetworkDisabledError(
            f"Network access for '{feature}' is disabled (offline mode). Blocked request to {host}.")


def client(feature: str, timeout: float = 20.0, **kwargs):
    """Return an httpx.Client that enforces the policy for ``feature`` on every request."""
    import httpx

    if feature not in FEATURES:
        raise ValueError(f"unknown network feature {feature!r}")

    def _hook(request):
        check_url(str(request.url), feature)

    hooks = kwargs.pop("event_hooks", {})
    hooks.setdefault("request", []).insert(0, _hook)
    headers = {"User-Agent": "JobMarketIntel/1.0 (+offline-first desktop app)"}
    headers.update(kwargs.pop("headers", {}))
    return httpx.Client(timeout=timeout, event_hooks=hooks, headers=headers,
                        follow_redirects=kwargs.pop("follow_redirects", True), **kwargs)


# ---------------------------------------------------------------- socket guard
_orig_connect = socket.socket.connect
_orig_connect_ex = socket.socket.connect_ex
_orig_getaddrinfo = socket.getaddrinfo


def _addr_host(sock, address):
    if sock.family in (socket.AF_INET, socket.AF_INET6) and isinstance(address, tuple):
        return str(address[0])
    return None  # AF_UNIX etc.


def _guarded_connect(self, address):
    host = _addr_host(self, address)
    if not host_permitted(host):
        raise NetworkDisabledError(f"Blocked outbound connection to {host} (offline mode)")
    return _orig_connect(self, address)


def _guarded_connect_ex(self, address):
    host = _addr_host(self, address)
    if not host_permitted(host):
        raise NetworkDisabledError(f"Blocked outbound connection to {host} (offline mode)")
    return _orig_connect_ex(self, address)


def _guarded_getaddrinfo(host, *args, **kwargs):
    h = host.decode() if isinstance(host, bytes) else host
    if h is not None and not host_permitted(str(h)):
        raise socket.gaierror(socket.EAI_NONAME, f"DNS lookup for {h} blocked (offline mode)")
    return _orig_getaddrinfo(host, *args, **kwargs)


def install_socket_guard(strict: bool = False) -> None:
    """Install the loopback-only guard. ``strict`` ignores the policy file (tests)."""
    global _guard_installed, _strict
    _strict = strict
    if _guard_installed:
        return
    socket.socket.connect = _guarded_connect
    socket.socket.connect_ex = _guarded_connect_ex
    socket.getaddrinfo = _guarded_getaddrinfo
    _guard_installed = True


def uninstall_socket_guard() -> None:
    global _guard_installed, _strict
    socket.socket.connect = _orig_connect
    socket.socket.connect_ex = _orig_connect_ex
    socket.getaddrinfo = _orig_getaddrinfo
    _guard_installed = False
    _strict = False
