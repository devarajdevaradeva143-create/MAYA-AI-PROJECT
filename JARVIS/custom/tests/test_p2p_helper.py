"""Tests for the optional WSS signaling helper (offer/answer relay only)."""

from __future__ import annotations

from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from custom.tools.p2p_helper import MAX_MESSAGE_BYTES, create_helper_app, random_room


def _assert_close(code: int, action) -> None:
    try:
        action()
    except WebSocketDisconnect as exc:
        assert exc.code == code
    else:  # pragma: no cover - the helper must close
        raise AssertionError("socket was not closed")


def test_health_and_room_id() -> None:
    client = TestClient(create_helper_app())

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert len(random_room()) >= 16


def test_two_roles_get_ready_and_relay_one_signal() -> None:
    client = TestClient(create_helper_app())
    with client.websocket_connect("/ws/room-abcdef12?role=offerer") as offerer:
        with client.websocket_connect("/ws/room-abcdef12?role=answerer") as answerer:
            assert offerer.receive_json() == {"type": "ready"}
            assert answerer.receive_json() == {"type": "ready"}

            offerer.send_text("signed-offer")
            relayed = answerer.receive_json()
            assert relayed == {"type": "signal", "payload": "signed-offer"}

            answerer.send_text("signed-answer")
            relayed = offerer.receive_json()
            assert relayed == {"type": "signal", "payload": "signed-answer"}


def _assert_connect_closed(client: TestClient, url: str, code: int) -> None:
    try:
        with client.websocket_connect(url):
            raise AssertionError("socket was not closed")
    except WebSocketDisconnect as exc:
        assert exc.code == code


def test_duplicate_role_is_rejected() -> None:
    client = TestClient(create_helper_app())
    with client.websocket_connect("/ws/room-abcdef12?role=offerer"):
        _assert_connect_closed(client, "/ws/room-abcdef12?role=offerer", 4409)


def test_short_room_and_bad_role_are_rejected() -> None:
    client = TestClient(create_helper_app())
    _assert_connect_closed(client, "/ws/short?role=offerer", 4400)
    _assert_connect_closed(client, "/ws/room-abcdef12?role=admin", 4400)


def test_peer_left_is_notified() -> None:
    client = TestClient(create_helper_app())
    with client.websocket_connect("/ws/room-abcdef12?role=offerer") as offerer:
        with client.websocket_connect("/ws/room-abcdef12?role=answerer"):
            assert offerer.receive_json() == {"type": "ready"}
        assert offerer.receive_json() == {"type": "peer_left"}


def test_room_can_be_reused_after_both_peers_leave() -> None:
    """Reconnection uses the same room id once the old sockets are gone."""
    client = TestClient(create_helper_app())

    def exchange(payload: str) -> None:
        with client.websocket_connect("/ws/room-abcdef12?role=offerer") as offerer:
            with client.websocket_connect("/ws/room-abcdef12?role=answerer") as answerer:
                assert offerer.receive_json() == {"type": "ready"}
                assert answerer.receive_json() == {"type": "ready"}
                offerer.send_text(payload)
                assert answerer.receive_json() == {
                    "type": "signal",
                    "payload": payload,
                }

    exchange("signed-offer-1")
    exchange("signed-offer-2")


def test_oversized_signal_is_rejected() -> None:
    client = TestClient(create_helper_app())
    with client.websocket_connect("/ws/room-abcdef12?role=offerer") as offerer:
        with client.websocket_connect("/ws/room-abcdef12?role=answerer"):
            assert offerer.receive_json() == {"type": "ready"}
            offerer.send_text("x" * (MAX_MESSAGE_BYTES + 1))
            _assert_close(4409, offerer.receive_json)
