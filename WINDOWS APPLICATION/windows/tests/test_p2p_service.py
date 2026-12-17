"""Tests for the Windows P2P facade and settings wiring."""

from __future__ import annotations

import sys
from types import ModuleType, SimpleNamespace

from custom.tools import p2p

from app.services import p2p_service
from app.settings_repository import _as_url, writable_keys


class _FakeSession:
    def __init__(self) -> None:
        self.identity = SimpleNamespace(device_id="maya-test")
        self.state = "new"
        self.on_message = None
        self.on_binary = None
        self.sent: list[tuple[str, dict]] = []
        self.raw: list[tuple[str, bytes]] = []
        self.opened: list[str] = []
        self.offers = 0
        self.peer_device_id = ""
        self.peer_fingerprint = "f" * 32
        self.short_auth_string = "A1B-2C3"

    async def create_offer(self) -> str:
        self.offers += 1
        self.state = "connecting"
        return "offer-payload"

    async def accept_offer(self, text: str) -> str:
        return "answer-payload"

    async def accept_answer(self, text: str) -> None:
        self.state = "connected"

    def send(self, channel: str, payload: dict) -> None:
        self.sent.append((channel, payload))

    def send_raw(self, channel: str, data: bytes) -> None:
        self.raw.append((channel, bytes(data)))

    def buffered_amount(self, channel: str = "tunnel") -> int:
        return 0

    async def wait_channel_open(self, channel: str = "tunnel", timeout: float = 15.0) -> None:
        self.opened.append(channel)

    async def close(self) -> None:
        self.state = "closed"


def test_url_accepts_wss() -> None:
    assert _as_url("wss://relay.example.test:443") == "wss://relay.example.test:443"


def test_settings_keys_are_wired() -> None:
    keys = writable_keys()
    assert "server.wan.enabled" in keys
    assert "server.wan.relay_url" in keys
    assert "p2p.enabled" in keys
    assert "wan_remote.enabled" not in keys


def test_create_offer_blocked_when_disabled(monkeypatch) -> None:
    monkeypatch.setattr(
        p2p_service,
        "load_settings",
        lambda: {"p2p": {"enabled": False, "turn": {}}},
    )
    facade = p2p_service.P2PService()
    result = facade.create_offer()
    assert result["ok"] is False
    assert result["code"] == "disabled"


def test_offer_answer_and_permission_gate(monkeypatch) -> None:
    settings = {
        "p2p": {
            "enabled": True,
            "turn": {"enabled": False, "host": ""},
        }
    }
    monkeypatch.setattr(p2p_service, "load_settings", lambda: settings)
    session = _FakeSession()
    facade = p2p_service.P2PService(session=session)

    offer = facade.create_offer()
    assert offer == {"ok": True, "payload": "offer-payload"}

    answer = facade.accept_offer("offer-payload")
    assert answer == {"ok": True, "payload": "answer-payload"}

    assert facade.accept_answer("answer-payload")["ok"] is True
    assert facade.status()["connected"] is True
    assert facade.status()["relay"] is False
    assert facade.status()["sas"] == "A1B-2C3"
    assert facade.status()["peer_fingerprint"] == "f" * 32

    denied = facade.send_chat("hello", confirm=lambda _a, _d: False)
    assert denied["code"] == "denied"
    assert session.sent == []

    allowed = facade.send_chat("hello", confirm=lambda _a, _d: True)
    assert allowed["ok"] is True
    assert session.sent == [("chat", {"text": "hello"})]

    facade.close()


def test_tunnel_is_disabled_with_the_feature_flag(monkeypatch) -> None:
    monkeypatch.setattr(
        p2p_service, "load_settings", lambda: {"p2p": {"enabled": False}}
    )
    facade = p2p_service.P2PService(session=_FakeSession())
    result = facade.start_tunnel("phone", confirm=lambda _a, _d: True)
    assert result["code"] == "disabled"
    assert facade.tunnel_status()["listening"] is False


def test_tunnel_only_opens_allowlisted_targets(monkeypatch) -> None:
    settings = {"p2p": {"enabled": True, "tunnel": {"port": 0}}}
    monkeypatch.setattr(p2p_service, "load_settings", lambda: settings)
    facade = p2p_service.P2PService(session=_FakeSession())

    result = facade.start_tunnel("0.0.0.0:22", confirm=lambda _a, _d: True)
    assert result["ok"] is False
    assert result["code"] == "tunnel_target_unknown"


def test_tunnel_needs_owner_confirmation(monkeypatch) -> None:
    settings = {"p2p": {"enabled": True, "tunnel": {"port": 0}}}
    monkeypatch.setattr(p2p_service, "load_settings", lambda: settings)
    facade = p2p_service.P2PService(session=_FakeSession())

    result = facade.start_tunnel("phone", confirm=lambda _a, _d: False)
    assert result["code"] == "denied"
    assert facade.tunnel_status()["listening"] is False


def test_tunnel_starts_on_loopback_and_stops(monkeypatch) -> None:
    settings = {"p2p": {"enabled": True, "tunnel": {"port": 0, "max_streams": 4}}}
    monkeypatch.setattr(p2p_service, "load_settings", lambda: settings)
    session = _FakeSession()
    facade = p2p_service.P2PService(session=session)
    try:
        result = facade.start_tunnel("phone", confirm=lambda _a, _d: True)
        assert result["ok"] is True, result
        assert result["target"] == "phone"
        assert result["port"] > 0
        assert session.opened == ["tunnel"]

        status = facade.tunnel_status()
        assert status["listening"] is True
        assert status["streams"] == 0
        assert status["port"] == result["port"]
        assert facade.status()["tunnel"]["listening"] is True

        facade.stop_tunnel()
        assert facade.tunnel_status()["listening"] is False
    finally:
        facade.close()


def test_remote_control_waits_for_explicit_approval(monkeypatch) -> None:
    settings = {"p2p": {"enabled": True, "turn": {"enabled": False, "host": ""}}}
    monkeypatch.setattr(p2p_service, "load_settings", lambda: settings)
    applied: list[list[dict]] = []
    fake_module = ModuleType("app.services.remote_service")
    fake_module.InputAdapter = lambda: SimpleNamespace(  # type: ignore[attr-defined]
        apply=lambda events: applied.append(events)
    )
    monkeypatch.setitem(sys.modules, "app.services.remote_service", fake_module)

    session = _FakeSession()
    facade = p2p_service.P2PService(session=session)
    facade._session_obj()  # wires on_message for injected sessions too

    events = [{"type": "key", "key": "a"}]
    session.on_message("control", {"action": "input", "events": events})
    assert facade.status()["pending_controls"] == 1
    assert applied == []

    denied = facade.approve_next_control(confirm=lambda _a, _d: False)
    assert denied["code"] == "denied"
    assert applied == []
    assert facade.status()["pending_controls"] == 1

    allowed = facade.approve_next_control(confirm=lambda _a, _d: True)
    assert allowed["ok"] is True
    assert applied == [events]
    assert facade.status()["pending_controls"] == 0

    facade.close()


def test_revoke_closes_only_the_matching_peer(monkeypatch, tmp_path) -> None:
    settings = {"p2p": {"enabled": True, "turn": {"enabled": False, "host": ""}}}
    monkeypatch.setattr(p2p_service, "load_settings", lambda: settings)
    session = _FakeSession()
    session.peer_device_id = "phone-1"
    facade = p2p_service.P2PService(
        session=session, pin_store=p2p.PeerPinStore(tmp_path / "pin.json")
    )

    assert facade.revoke("") is False
    assert facade.revoke("another-phone") is False
    assert session.state == "new"

    assert facade.revoke("phone-1") is True
    assert session.state == "closed"


def test_revoke_clears_a_persisted_pin_even_without_a_live_session(
    monkeypatch, tmp_path
) -> None:
    settings = {"p2p": {"enabled": True, "turn": {"enabled": False, "host": ""}}}
    monkeypatch.setattr(p2p_service, "load_settings", lambda: settings)
    identity = p2p.IdentityStore(tmp_path / "id.json").load_or_create()
    store = p2p.PeerPinStore(tmp_path / "pin.json")
    store.save("phone-1", identity.public_key_b64, identity.fingerprint)
    facade = p2p_service.P2PService(pin_store=store)

    assert facade.revoke("another-phone") is False
    assert store.load()["device_id"] == "phone-1"

    assert facade.revoke("phone-1") is True
    assert store.load() == {}


def test_close_stops_the_loop_and_allows_a_new_offer(monkeypatch) -> None:
    settings = {"p2p": {"enabled": True, "turn": {"enabled": False, "host": ""}}}
    monkeypatch.setattr(p2p_service, "load_settings", lambda: settings)
    session = _FakeSession()
    facade = p2p_service.P2PService(session=session)
    try:
        assert facade.create_offer()["ok"] is True
        assert facade.status()["state"] == "connecting"

        assert facade.close()["ok"] is True
        assert session.state == "closed"
        assert facade._loop is None

        # Reconnecting starts a fresh loop and reuses the session object.
        assert facade.create_offer()["ok"] is True
        assert session.offers == 2
        assert facade.status()["state"] == "connecting"
    finally:
        facade.close()
