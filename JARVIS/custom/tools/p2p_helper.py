"""Optional tiny WSS signaling helper (offer/answer only).

The helper is deliberately dumb: two clients join a random room, and text
messages are forwarded to the other side. It never stores payloads, never sees
media or tunnel bytes, and never authenticates users. The room id is the only
secret; use a long random value and a TLS endpoint you control.

Run it on any small host::

    python -m custom.tools.p2p_helper serve --host 0.0.0.0 --port 8765

Clients connect to ``wss://host/ws/<room>?role=offerer|answerer``. A message is
either ``{"type": "signal", "payload": "<signed offer/answer>"}`` or a status
frame from the helper. Both offers and answers are already signed by the P2P
identity, so the helper cannot forge them.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import secrets
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

logger = logging.getLogger("maya.p2p.helper")

MAX_ROOM_CHARS = 64
MAX_MESSAGE_BYTES = 96 * 1024
ROLES = ("offerer", "answerer")


def _peer_role(role: str) -> str:
    return "answerer" if role == "offerer" else "offerer"


def create_helper_app() -> FastAPI:
    """Build the FastAPI app. Rooms live only in this process."""
    app = FastAPI(
        title="Maya P2P signaling helper",
        version="1.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    rooms: dict[str, dict[str, WebSocket]] = {}

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {"status": "ok", "rooms": len(rooms)}

    @app.websocket("/ws/{room}")
    async def signaling(websocket: WebSocket, room: str) -> None:
        role = str(websocket.query_params.get("role", "")).strip().lower()
        if role not in ROLES or not (8 <= len(room) <= MAX_ROOM_CHARS):
            await websocket.close(code=4400)
            return
        peers = rooms.setdefault(room, {})
        if role in peers:
            await websocket.close(code=4409)
            return
        peers[role] = websocket
        await websocket.accept()
        try:
            if len(peers) == 2:
                for peer in peers.values():
                    await peer.send_json({"type": "ready"})
            while True:
                message = await websocket.receive_text()
                if len(message.encode("utf-8")) > MAX_MESSAGE_BYTES:
                    await websocket.close(code=4409)
                    return
                other = peers.get(_peer_role(role))
                if other is not None:
                    await other.send_json({"type": "signal", "payload": message})
        except WebSocketDisconnect:
            pass
        finally:
            if peers.get(role) is websocket:
                peers.pop(role, None)
            if not peers:
                rooms.pop(room, None)
            other = peers.get(_peer_role(role))
            if other is not None:
                try:
                    await other.send_json({"type": "peer_left"})
                except Exception:  # noqa: BLE001 - best effort notification
                    pass

    return app


# -- client side -------------------------------------------------------------


def _ws_url(base: str, room: str, role: str) -> str:
    base = base.strip().rstrip("/")
    if base.startswith("https://"):
        base = "wss://" + base[len("https://") :]
    elif base.startswith("http://"):
        base = "ws://" + base[len("http://") :]
    if not base.startswith(("ws://", "wss://")):
        base = "wss://" + base
    return f"{base}/ws/{room}?role={role}"


async def _receive_signal(websocket: Any) -> str:
    while True:
        raw = await websocket.recv()
        try:
            frame = json.loads(raw)
        except (TypeError, ValueError):
            continue
        kind = frame.get("type") if isinstance(frame, dict) else None
        if kind == "signal":
            return str(frame.get("payload", ""))
        if kind == "peer_left":
            raise ConnectionError("The other device left the helper room")


async def helper_create_offer(
    base_url: str,
    room: str,
    offer: str,
    *,
    timeout: float = 120.0,
) -> str:
    """Send an offer through the helper and return the peer's answer."""
    import websockets

    async with websockets.connect(
        _ws_url(base_url, room, "offerer"), max_size=MAX_MESSAGE_BYTES
    ) as websocket:
        await websocket.send(offer)
        return await asyncio.wait_for(_receive_signal(websocket), timeout)


async def helper_accept_offer(
    base_url: str,
    room: str,
    make_answer: Callable[[str], Awaitable[str]],
    *,
    timeout: float = 120.0,
) -> str:
    """Wait for an offer, let the caller sign an answer, and send it back."""
    import websockets

    async with websockets.connect(
        _ws_url(base_url, room, "answerer"), max_size=MAX_MESSAGE_BYTES
    ) as websocket:
        offer = await asyncio.wait_for(_receive_signal(websocket), timeout)
        answer = await make_answer(offer)
        await websocket.send(answer)
        return answer


def random_room() -> str:
    """A 24-char room id; share it out of band (QR/copy-paste)."""
    return secrets.token_urlsafe(18)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Maya P2P signaling helper")
    parser.add_argument("command", choices=["serve", "room"], nargs="?", default="serve")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)
    if args.command == "room":
        print(random_room())
        return 0
    import uvicorn

    uvicorn.run(create_helper_app(), host=args.host, port=args.port, log_level="warning")
    return 0


if __name__ == "__main__":  # pragma: no cover - manual entry point
    raise SystemExit(main())
