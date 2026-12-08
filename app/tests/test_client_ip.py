"""The rate-limit key must come from a source the caller cannot edit."""
from spu import config
from spu.security import client_ip_from

KEY = "k" * 40


def test_without_edge_key_the_peer_address_is_used(monkeypatch):
    monkeypatch.setattr(config, "EDGE_KEY", "")
    monkeypatch.setattr(config, "TRUST_PROXY_HEADERS", True)
    headers = {"x-spu-client-ip": "1.2.3.4", "cf-connecting-ip": "5.6.7.8", "x-forwarded-for": "9.9.9.9"}
    assert client_ip_from(headers, "10.0.0.1") == "10.0.0.1"


def test_worker_header_needs_the_right_key(monkeypatch):
    monkeypatch.setattr(config, "EDGE_KEY", KEY)
    monkeypatch.setattr(config, "TRUST_PROXY_HEADERS", True)
    good = {"x-spu-edge-key": KEY, "x-spu-client-ip": "1.2.3.4", "cf-connecting-ip": "5.6.7.8"}
    assert client_ip_from(good, "10.0.0.1") == "1.2.3.4"
    forged = {"x-spu-edge-key": "wrong" * 8, "x-spu-client-ip": "1.2.3.4", "cf-connecting-ip": "5.6.7.8"}
    assert client_ip_from(forged, "10.0.0.1") == "5.6.7.8"


def test_forwarded_for_is_never_trusted(monkeypatch):
    monkeypatch.setattr(config, "EDGE_KEY", KEY)
    monkeypatch.setattr(config, "TRUST_PROXY_HEADERS", True)
    assert client_ip_from({"x-forwarded-for": "1.2.3.4, 5.6.7.8"}, "10.0.0.1") == "10.0.0.1"


def test_bad_addresses_are_ignored(monkeypatch):
    monkeypatch.setattr(config, "EDGE_KEY", KEY)
    monkeypatch.setattr(config, "TRUST_PROXY_HEADERS", True)
    headers = {"x-spu-edge-key": KEY, "x-spu-client-ip": "not-an-ip", "cf-connecting-ip": "x" * 300}
    assert client_ip_from(headers, "10.0.0.1") == "10.0.0.1"


def test_mcp_uses_cloudflare_header_without_edge_key(monkeypatch):
    monkeypatch.setattr(config, "EDGE_KEY", "")
    monkeypatch.setattr(config, "TRUST_PROXY_HEADERS", True)
    assert client_ip_from({"cf-connecting-ip": "5.6.7.8"}, "10.0.0.1", edge=False) == "5.6.7.8"
    monkeypatch.setattr(config, "TRUST_PROXY_HEADERS", False)
    assert client_ip_from({"cf-connecting-ip": "5.6.7.8"}, "10.0.0.1", edge=False) == "10.0.0.1"
