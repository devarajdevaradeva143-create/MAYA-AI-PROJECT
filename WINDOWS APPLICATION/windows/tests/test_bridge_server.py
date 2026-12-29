"""Tauri UI bridge server: auth, endpoints, streaming and service adapters."""

from __future__ import annotations

import time
from pathlib import Path

import pytest
from custom.tools.security import SecurityManager
from fastapi.testclient import TestClient

from app.bridge_server import BridgeState, create_app
from app.services.security_service import SecurityService
from app.settings_repository import SettingsRepository

TOKEN = "test-bridge-token"


@pytest.fixture
def state(tmp_path: Path) -> BridgeState:
    bridge_state = BridgeState(TOKEN)
    bridge_state._settings = SettingsRepository(
        tmp_path / "settings.yaml", tmp_path / "backups"
    )
    return bridge_state


@pytest.fixture
def client(state: BridgeState) -> TestClient:
    app = create_app(state)
    return TestClient(app, headers={"Authorization": f"Bearer {TOKEN}"})


def test_health_open_and_api_requires_token(client: TestClient) -> None:
    assert client.get("/health").json()["service"] == "maya-bridge"
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/health").json()["bridge"] == "online"
    assert client.get("/api/health", headers={"Authorization": "Bearer nope"}).status_code == 401
    assert client.get("/api/health", headers={"Authorization": ""}).status_code == 401
    assert client.get("/api/health", headers={"X-Maya-Token": TOKEN}).status_code == 200


def test_native_status_selftest_and_reset(client: TestClient) -> None:
    status = client.get("/api/native/status").json()
    assert status["python"]["active"] is True
    assert "rust" in status and "cpp" in status

    result = client.post("/api/native/selftest").json()
    assert result["ok"] is True
    assert isinstance(result["summary"], str) and result["summary"]

    reset = client.post("/api/native/reset").json()
    assert reset["ok"] is True
    assert reset["status"]["python"]["active"] is True


def test_settings_get_and_update_whitelist(client: TestClient, state: BridgeState) -> None:
    data = client.get("/api/settings").json()
    assert data["values"]["ui.theme"] == "system"
    assert data["values"]["server.port"] == 8420
    assert "cloud_configured" in data
    assert "values" in data

    updated = client.post(
        "/api/settings",
        json={"changes": {"ui.theme": "light", "server.auto_start": True}},
    )
    assert updated.status_code == 200
    assert updated.json()["values"]["ui.theme"] == "light"
    assert updated.json()["values"]["server.auto_start"] is True
    assert state.settings.get("ui.theme") == "light"

    rejected = client.post("/api/settings", json={"changes": {"engine.secret": "x"}})
    assert rejected.status_code == 400
    invalid = client.post("/api/settings", json={"changes": {"ui.theme": "rainbow"}})
    assert invalid.status_code == 400
    assert client.post("/api/settings", json={"changes": {}}).status_code == 400
    assert client.post("/api/settings", json={}).status_code == 400


def test_monitor_snapshot_has_telemetry_and_processes(client: TestClient) -> None:
    snap = client.get("/api/monitor").json()
    assert snap["cpu"]["percent"] is not None or snap["cpu"]["cores"] >= 1
    assert snap["ram"]["total_gb"] > 0
    assert isinstance(snap["disks"], list)
    assert isinstance(snap["top_processes"], list)
    assert len(snap["top_processes"]) <= 5


class _FakeChat:
    def __init__(self) -> None:
        self.persona = "maya"
        self.model = "fake-model"
        self.engine_enabled = True
        self.cloud_enabled = False
        self.cloud_configured = False
        self.cloud_model = ""
        self.cancelled = False
        self._messages = [
            {"role": "user", "content": "hi"},
            {"role": "assistant", "content": "hello"},
        ]

    def messages(self):
        return list(self._messages)

    def stream(self, text: str):
        if text == "boom":
            raise RuntimeError("engine is offline")
        yield "Hel"
        yield f"lo {self.persona}"

    def cancel(self) -> None:
        self.cancelled = True

    def set_persona(self, persona: str) -> None:
        self.persona = persona

    def new_chat(self) -> None:
        self._messages = []


def test_chat_stream_events_and_controls(client: TestClient, state: BridgeState) -> None:
    state._chat = _FakeChat()
    payload = client.get("/api/chat").json()
    assert payload["persona"] == "maya"
    assert payload["personas"]["teacher"] == "English Teacher"
    assert len(payload["messages"]) == 2

    switched = client.post("/api/chat/persona", json={"persona": "teacher"}).json()
    assert switched["persona"] == "teacher"

    with client.stream(
        "POST", "/api/chat", json={"message": "hi", "persona": "teacher"}
    ) as response:
        assert response.status_code == 200
        body = "".join(response.iter_text())
    assert '"type": "chunk"' in body
    assert "lo teacher" in body
    assert '"type": "done"' in body

    with client.stream("POST", "/api/chat", json={"message": "boom"}) as response:
        body = "".join(response.iter_text())
    assert '"type": "error"' in body
    assert "engine is offline" in body

    assert client.post("/api/chat/cancel").json()["ok"] is True
    assert state._chat.cancelled is True
    cleared = client.post("/api/chat/new").json()
    assert cleared["messages"] == []
    assert client.post("/api/chat", json={"message": "  "}).status_code == 400


class _FakeVoice:
    def status(self):
        return {"stt": {"available": True}, "tts": {"available": True}}

    def listen_once(self, seconds=None, lang=None):
        if seconds == 99:
            raise RuntimeError("no microphone found")
        return f"heard in {lang}"

    def speak(self, text: str, lang: str = "english"):
        return f"[TTS] Spoke: {text} ({lang})"

    def stop_speaking(self) -> bool:
        return True


def test_voice_endpoints(client: TestClient, state: BridgeState) -> None:
    state._voice = _FakeVoice()
    status = client.get("/api/voice/status").json()
    assert status["stt"]["available"] is True
    assert "native" in status

    heard = client.post("/api/voice/listen", json={"lang": "en"}).json()
    assert heard["text"] == "heard in en"
    failed = client.post("/api/voice/listen", json={"seconds": 99})
    assert failed.status_code == 503
    assert "no microphone" in failed.json()["detail"]

    spoke = client.post("/api/voice/speak", json={"text": "Hi", "lang": "ta"}).json()
    assert "Spoke: Hi" in spoke["message"]
    assert client.post("/api/voice/speak", json={"text": ""}).status_code == 400
    assert client.post("/api/voice/stop").json()["stopped"] is True


class _FakePairing:
    def generate_pin(self):
        expires = time.time() + 120
        return "482913", expires

    def generate_qr(self, host, port, name):
        return {"v": 1, "host": host, "port": port, "name": name}

    def qr_expires_at(self):
        return time.time() + 120


class _FakeServices:
    host = "192.168.1.20"


class _FakeServer:
    def __init__(self) -> None:
        self.running = False
        self.host = "0.0.0.0"
        self.port = 8420
        self.bound_port = None
        self.services = _FakeServices()
        self.pairing = _FakePairing()

    def start(self, timeout: float = 15.0) -> None:
        self.running = True
        self.bound_port = 8420

    def stop(self, timeout: float = 5.0) -> None:
        self.running = False
        self.bound_port = None


def test_phone_endpoints(client: TestClient, monkeypatch) -> None:
    from app.services import server_service

    fake = _FakeServer()
    monkeypatch.setattr(server_service, "_SHARED_SERVICE", None)

    def _shared():
        server_service._SHARED_SERVICE = fake
        return fake

    def _stop() -> None:
        fake.stop()
        server_service._SHARED_SERVICE = None

    monkeypatch.setattr(server_service, "shared_server_service", _shared)
    monkeypatch.setattr(server_service, "stop_shared_server", _stop)
    monkeypatch.setattr(server_service, "lan_ip", lambda: "192.168.1.20")

    status = client.get("/api/phone/status").json()
    assert status["running"] is False
    assert status["port"] == 8420
    assert client.post("/api/phone/pin").status_code == 409
    assert client.post("/api/phone/qr").status_code == 409

    started = client.post("/api/phone/start").json()
    assert started["running"] is True
    assert started["lan_ip"] == "192.168.1.20"
    assert started["url"] == "http://192.168.1.20:8420"

    pin = client.post("/api/phone/pin").json()
    assert pin["pin"] == "482913"
    assert pin["expires_in"] > 0

    qr = client.post("/api/phone/qr").json()
    assert qr["png_base64"].startswith("iVBOR")
    assert qr["host"] == "192.168.1.20"

    stopped = client.post("/api/phone/stop").json()
    assert stopped["running"] is False


def test_security_endpoints_with_real_store(
    client: TestClient, state: BridgeState, tmp_path: Path
) -> None:
    manager = SecurityManager(path=tmp_path / "security.json")
    state._security = SecurityService(manager=manager)

    status = client.get("/api/security/status").json()
    assert status["pin_set"] is False
    assert status["locked"] is False

    set_pin = client.post("/api/security/set-pin", json={"pin": "2468"}).json()
    assert set_pin["status"]["pin_set"] is True
    assert set_pin["status"]["locked"] is True

    wrong = client.post("/api/security/unlock", json={"pin": "0000"}).json()
    assert wrong["unlocked"] is False
    right = client.post("/api/security/unlock", json={"pin": "2468"}).json()
    assert right["unlocked"] is True

    locked = client.post("/api/security/lock").json()
    assert locked["status"]["locked"] is True
    assert locked["message"]


def test_teacher_diagnostics_and_unknown_route(client: TestClient) -> None:
    teacher = client.get("/api/teacher").json()
    content = teacher["content"]
    assert content["daily_word"]["word"] == "serendipity"
    assert len(content["grammar"]) >= 3
    assert "topics" in teacher and "levels" in teacher

    diag = client.get("/api/diagnostics").json()
    assert diag["app_version"]
    assert diag["python"]
    assert "native" in diag
    assert "settings" in diag["paths"]
    assert isinstance(diag["log_tail"], list)

    assert client.get("/api/nope").status_code == 404
