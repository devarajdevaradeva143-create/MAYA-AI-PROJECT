"""Health, LAN guard, token auth and pairing tests."""

from __future__ import annotations

import hashlib
import json

from fastapi.testclient import TestClient

from tests.fakes import (
    DEVICE_ID,
    OTHER_DEVICE_ID,
    auth,
    error_code,
    make_harness,
    pair_device,
)


def test_health_shape_without_auth(tmp_path) -> None:
    harness = make_harness(tmp_path)

    response = harness.client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["app"] == "maya-laptop"
    assert body["api"] == 1
    assert body["platform"] == "windows"
    assert body["model"] == "qwen3.5-2b-FLM"
    assert body["engine"] == "lemonade"
    assert "chat" in body["capabilities"]
    assert "voice_stt" in body["capabilities"]
    assert body["paired_devices"] == 0
    assert body["uptime_s"] >= 60


def test_public_client_is_rejected(tmp_path) -> None:
    harness = make_harness(tmp_path)
    public = TestClient(harness.app, client=("8.8.8.8", 12345))

    health = public.get("/api/v1/health")
    chat = public.post("/api/v1/chat", json={})

    assert health.status_code == 403
    assert error_code(health) == 4002
    assert chat.status_code == 403
    assert error_code(chat) == 4002


def test_lan_guard_can_be_disabled(tmp_path) -> None:
    harness = make_harness(tmp_path, lan_only=False)
    public = TestClient(harness.app, client=("8.8.8.8", 12345))

    assert public.get("/api/v1/health").status_code == 200


def test_protected_endpoint_requires_token(tmp_path) -> None:
    harness = make_harness(tmp_path)

    response = harness.client.get("/api/v1/pair/devices")

    assert response.status_code == 401
    assert error_code(response) == 1001


def test_valid_pin_returns_token_and_stores_only_hash(tmp_path) -> None:
    harness = make_harness(tmp_path)
    pin, pin_expires_at = harness.pairing.generate_pin()

    response = harness.client.post(
        "/api/v1/pair/claim",
        # The phone pairs through the address it can actually reach; the
        # response must echo that host instead of the startup-cached one.
        headers={"Host": "192.168.1.50:8420"},
        json={
            "device_id": DEVICE_ID,
            "device_name": "Devaraj Phone",
            "pin": pin,
            "app_version": "0.1.0",
            "api": 1,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["token"].startswith("maya_")
    assert body["api"] == 1
    assert body["laptop_name"] == "Test-Laptop"
    assert body["host"] == "192.168.1.50"
    assert body["port"] == 8420
    assert body["scopes"] == ["chat", "monitor", "screen", "input", "files"]
    # Token TTL (30 days), not the 120 s PIN expiry.
    assert body["expires_at"] > pin_expires_at

    raw = (tmp_path / "tokens.json").read_text(encoding="utf-8")
    assert body["token"] not in raw
    assert hashlib.sha256(body["token"].encode()).hexdigest() in raw
    stored = json.loads(raw)
    assert stored["devices"][DEVICE_ID]["token_hash"]


def test_wrong_pin_counts_and_locks_out(tmp_path) -> None:
    harness = make_harness(tmp_path)
    pin, _ = harness.pairing.generate_pin()
    wrong = "000000" if pin != "000000" else "111111"

    codes = []
    for _ in range(5):
        response = harness.client.post(
            "/api/v1/pair/claim",
            json={
                "device_id": DEVICE_ID,
                "device_name": "Phone",
                "pin": wrong,
                "app_version": "0.1.0",
                "api": 1,
            },
        )
        codes.append((response.status_code, error_code(response)))

    assert codes[0] == (401, 1003)
    assert codes[-1] == (429, 1005)


def test_expired_pin_returns_1004(tmp_path) -> None:
    harness = make_harness(tmp_path)
    pin, _ = harness.pairing.generate_pin()
    harness.pairing._pin.expires_at = 0  # noqa: SLF001 - TTL test

    response = harness.client.post(
        "/api/v1/pair/claim",
        json={
            "device_id": DEVICE_ID,
            "device_name": "Phone",
            "pin": pin,
            "app_version": "0.1.0",
            "api": 1,
        },
    )

    assert response.status_code == 401
    assert error_code(response) == 1004


def test_qr_claim_is_single_use(tmp_path) -> None:
    harness = make_harness(tmp_path)
    payload = harness.pairing.generate_qr("192.168.1.50", 8420, "Test-Laptop")
    body = {
        "qr_token": payload["t"],
        "device_id": DEVICE_ID,
        "device_name": "Phone",
        "app_version": "0.1.0",
        "api": 1,
    }

    first = harness.client.post("/api/v1/pair/qr/claim", json=body)
    second = harness.client.post("/api/v1/pair/qr/claim", json=body)

    assert first.status_code == 200
    assert first.json()["token"].startswith("maya_")
    assert second.status_code == 401
    assert error_code(second) == 1004


def test_refresh_rotates_the_token(tmp_path) -> None:
    harness = make_harness(tmp_path)
    token = pair_device(harness)

    response = harness.client.post(
        "/api/v1/pair/refresh",
        json={"device_id": DEVICE_ID},
        headers=auth(token),
    )

    assert response.status_code == 200
    refreshed = response.json()["token"]
    assert refreshed != token
    assert harness.client.get("/api/v1/pair/devices", headers=auth(token)).status_code == 401
    assert harness.client.get("/api/v1/pair/devices", headers=auth(refreshed)).status_code == 200


def test_refresh_rejects_another_device_id(tmp_path) -> None:
    harness = make_harness(tmp_path)
    token = pair_device(harness)

    response = harness.client.post(
        "/api/v1/pair/refresh",
        json={"device_id": OTHER_DEVICE_ID},
        headers=auth(token),
    )

    assert response.status_code == 403
    assert error_code(response) == 4002


def test_device_list_marks_current(tmp_path) -> None:
    harness = make_harness(tmp_path)
    token = pair_device(harness)
    pair_device(harness, device_id=OTHER_DEVICE_ID, name="Old Phone")

    response = harness.client.get("/api/v1/pair/devices", headers=auth(token))

    assert response.status_code == 200
    devices = response.json()["devices"]
    assert len(devices) == 2
    assert devices[0]["scopes"] == ["chat", "monitor", "screen", "input", "files"]
    current = [device for device in devices if device["current"]]
    assert len(current) == 1
    assert current[0]["device_id"] == DEVICE_ID


def test_revoke_invalidates_the_token(tmp_path) -> None:
    harness = make_harness(tmp_path)
    token = pair_device(harness)
    other = pair_device(harness, device_id=OTHER_DEVICE_ID, name="Old Phone")
    harness.app.state.tokens.set_scopes(DEVICE_ID, ["admin", "chat"])

    response = harness.client.delete(
        f"/api/v1/pair/devices/{OTHER_DEVICE_ID}",
        headers=auth(token),
    )

    assert response.status_code == 200
    assert response.json() == {"revoked": True}
    revoked = harness.client.get("/api/v1/pair/devices", headers=auth(other))
    assert revoked.status_code == 401
    assert error_code(revoked) == 1007


def test_revoke_requires_admin_for_other_devices(tmp_path) -> None:
    harness = make_harness(tmp_path)
    token = pair_device(harness)
    other = pair_device(harness, device_id=OTHER_DEVICE_ID, name="Old Phone")

    response = harness.client.delete(
        f"/api/v1/pair/devices/{OTHER_DEVICE_ID}",
        headers=auth(token),
    )

    assert response.status_code == 403
    assert error_code(response) == 4003
    # The other device is untouched.
    assert harness.client.get("/api/v1/pair/devices", headers=auth(other)).status_code == 200


def test_revoke_self_is_allowed_without_admin(tmp_path) -> None:
    harness = make_harness(tmp_path)
    token = pair_device(harness)

    response = harness.client.delete(
        f"/api/v1/pair/devices/{DEVICE_ID}",
        headers=auth(token),
    )

    assert response.status_code == 200
    assert harness.client.get("/api/v1/pair/devices", headers=auth(token)).status_code == 401


def test_missing_chat_scope_is_forbidden(tmp_path) -> None:
    harness = make_harness(tmp_path)
    token = pair_device(harness)
    harness.app.state.tokens.set_scopes(DEVICE_ID, ["monitor"])

    response = harness.client.post(
        "/api/v1/chat",
        json={
            "conversation_id": "c1",
            "persona": "maya",
            "messages": [{"role": "user", "content": "hi"}],
        },
        headers=auth(token),
    )

    assert response.status_code == 403
    assert error_code(response) == 4003


def test_missing_screen_scope_blocks_remote_start(tmp_path) -> None:
    harness = make_harness(tmp_path)
    token = pair_device(harness)
    harness.app.state.tokens.set_scopes(DEVICE_ID, ["chat", "monitor"])

    response = harness.client.post(
        "/api/v1/pc/remote/start",
        json={},
        headers=auth(token),
    )

    assert response.status_code == 403
    assert error_code(response) == 4003


def test_revoke_clears_active_remote_session(tmp_path) -> None:
    harness = make_harness(tmp_path)
    pair_device(harness)  # side effect: device is paired
    session_token, _ = harness.app.state.remote.create(DEVICE_ID)
    assert harness.app.state.remote.status(session_token, DEVICE_ID) is not None

    harness.app.state.tokens.revoke(DEVICE_ID)

    assert harness.app.state.remote.status(session_token, DEVICE_ID) is None


def test_device_limit_is_enforced(tmp_path) -> None:
    harness = make_harness(tmp_path, max_devices=1)
    pair_device(harness)

    pin, _ = harness.pairing.generate_pin()
    response = harness.client.post(
        "/api/v1/pair/claim",
        json={
            "device_id": OTHER_DEVICE_ID,
            "device_name": "Second Phone",
            "pin": pin,
            "app_version": "0.1.0",
            "api": 1,
        },
    )

    assert response.status_code == 403
    assert error_code(response) == 4002


def test_error_envelope_for_unknown_route(tmp_path) -> None:
    harness = make_harness(tmp_path)

    response = harness.client.get("/api/v1/nope")

    assert response.status_code == 404
    assert error_code(response) == 2004


def test_token_store_phone_history_window_cap_and_gap(tmp_path) -> None:
    from custom.server.auth import (
        PHONE_HISTORY_MAX,
        PHONE_HISTORY_WINDOW_S,
        TokenStore,
    )

    store = TokenStore(tmp_path / "tokens.json")
    base = 1_760_100_000.0
    store.add(
        device_id="d1",
        name="Phone",
        token_hash="h",
        expires_at=int(base + 9999),
        now=base,
    )

    # 40 samples at 2 s intervals (80 s span): only the last 60 s / 30 survive.
    for i in range(40):
        store.update_phone_stats(
            "d1",
            {
                "battery_percent": 50 + i,
                "storage_used_percent": 20,
                "ram_used_percent": 60 + i,
                "cpu_percent": 10 + i,
            },
            now=base + i * 2.0,
        )

    history = store.phone_history("d1", now=base + 39 * 2.0)
    assert len(history) == PHONE_HISTORY_MAX
    assert history[0]["battery_percent"] == 50 + (40 - PHONE_HISTORY_MAX)
    assert history[-1]["battery_percent"] == 89
    assert history[-1]["cpu_percent"] == 49

    # Repeats under 1.5 s are skipped (poll + WS can deliver same snapshot).
    endpoint = base + 39 * 2.0
    store.update_phone_stats("d1", {"battery_percent": 99}, now=endpoint + 0.5)
    assert store.phone_history("d1", now=endpoint + 0.5)[-1]["battery_percent"] == 89
    store.update_phone_stats("d1", {"battery_percent": 99}, now=endpoint + 2.0)
    assert store.phone_history("d1", now=endpoint + 2.0)[-1]["battery_percent"] == 99

    # Samples older than the 60 s window age out.
    later = endpoint + 2.0 + PHONE_HISTORY_WINDOW_S + 1.0
    assert store.phone_history("d1", now=later) == []

    # History is memory-only: never written to the token file.
    raw = (tmp_path / "tokens.json").read_text(encoding="utf-8")
    assert '"history"' not in raw
    assert '"battery_percent"' not in raw
    assert '"cpu_percent"' not in raw

    # Revoking a device drops its history too.
    store.update_phone_stats("d1", {"battery_percent": 77}, now=later + 1.0)
    assert store.phone_history("d1", now=later + 1.0)
    store.revoke("d1")
    assert store.phone_history("d1", now=later + 1.0) == []
