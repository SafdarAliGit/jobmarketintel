import socket

import httpx
import pytest

from jmi_shared import netguard


@pytest.fixture(autouse=True)
def _offline(tmp_path, monkeypatch):
    monkeypatch.setenv("JMI_HOME", str(tmp_path))
    netguard._cache.update(mtime=None, checked=0.0, policy=None)
    yield
    netguard._cache.update(mtime=None, checked=0.0, policy=None)


def test_default_is_offline():
    assert netguard.current_policy()["online_mode"] is False
    assert not netguard.feature_allowed("search_api")


def test_client_blocks_external_but_allows_loopback():
    with netguard.client("search_api") as c:
        with pytest.raises(netguard.NetworkDisabledError):
            c.get("https://example.com/")
        with pytest.raises(httpx.ConnectError):  # loopback permitted (nothing listening)
            c.get("http://127.0.0.1:9/")


def test_policy_file_enables_feature():
    netguard.write_policy(True, {"search_api": True})
    netguard._cache["checked"] = 0
    assert netguard.feature_allowed("search_api")
    assert not netguard.feature_allowed("scraping")


def test_online_mode_off_overrides_features():
    netguard.write_policy(False, {"search_api": True})
    netguard._cache["checked"] = 0
    assert not netguard.feature_allowed("search_api")


def test_temporarily_allow_is_scoped():
    with netguard.temporarily_allow("external_ai"):
        assert netguard.feature_allowed("external_ai")
    assert not netguard.feature_allowed("external_ai")


def test_socket_guard_blocks_non_loopback():
    netguard.install_socket_guard(strict=True)
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        with pytest.raises(netguard.NetworkDisabledError):
            s.connect(("93.184.216.34", 80))
        s.close()
        with pytest.raises(socket.gaierror):
            socket.getaddrinfo("example.com", 443)
        s2 = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        with pytest.raises(ConnectionRefusedError):
            s2.connect(("127.0.0.1", 9))  # loopback passes the guard
        s2.close()
    finally:
        netguard.uninstall_socket_guard()


def test_loopback_detection():
    assert netguard.is_loopback_host("localhost")
    assert netguard.is_loopback_host("127.0.0.5")
    assert netguard.is_loopback_host("::1")
    assert not netguard.is_loopback_host("10.0.0.1")
    assert not netguard.is_loopback_host("example.com")


def test_log_redaction():
    from jmi_shared.logging_setup import redact
    s = redact("GET https://api.x.com/s?app_id=1&app_key=SECRET123 Authorization: Bearer abc.def api_key=zzz")
    assert "SECRET123" not in s and "abc.def" not in s and "zzz" not in s
