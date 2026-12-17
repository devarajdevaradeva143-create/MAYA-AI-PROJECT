"""Windows-app facade for the local-first internet P2P session.

Every state-changing action passes through an explicit owner confirmation.
No cloud endpoint, no auto-connect, no autonomous command execution.
"""

from __future__ import annotations

import asyncio
import base64
import logging
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from custom.config import load_settings
from custom.tools.p2p import (
    P2PError,
    P2PSession,
    PeerPinStore,
    chunk_file,
)
from custom.tools.p2p_tunnel import TUNNEL_PORT, TUNNEL_TARGETS, TunnelBridge

logger = logging.getLogger("maya.p2p")

ConfirmCallback = Callable[[str, dict[str, Any]], bool]


def _settings() -> dict[str, Any]:
    try:
        return load_settings()
    except Exception:  # pragma: no cover - config must never break UI
        return {}


def _error(exc: Exception) -> dict[str, Any]:
    if isinstance(exc, P2PError):
        return {"ok": False, "code": exc.code, "error": exc.message}
    return {"ok": False, "code": "p2p_error", "error": str(exc)}


class P2PService:
    """Owns one WebRTC session and a dedicated asyncio loop."""

    def __init__(
        self,
        session: P2PSession | None = None,
        pin_store: PeerPinStore | None = None,
    ) -> None:
        self._session = session
        self._pin_store = pin_store
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._confirm: ConfirmCallback | None = None
        self._incoming: list[dict[str, Any]] = []
        self._pending_lock = threading.Lock()
        self._pending_controls: list[dict[str, Any]] = []
        self._bridge: TunnelBridge | None = None
        self._bridge_target = ""
        self._tunnel_events: list[dict[str, Any]] = []
        self._offerer = True

    # -- loop ---------------------------------------------------------

    def _ensure_loop(self) -> asyncio.AbstractEventLoop:
        if self._loop is None or self._loop.is_closed():
            self._loop = asyncio.new_event_loop()
            self._thread = threading.Thread(
                target=self._run_loop,
                args=(self._loop,),
                name="maya-p2p",
                daemon=True,
            )
            self._thread.start()
        return self._loop

    @staticmethod
    def _run_loop(loop: asyncio.AbstractEventLoop) -> None:
        asyncio.set_event_loop(loop)
        loop.run_forever()

    def _run(self, coro: Any, timeout: float = 30.0) -> Any:
        loop = self._ensure_loop()
        return asyncio.run_coroutine_threadsafe(coro, loop).result(timeout)

    def _session_obj(self) -> P2PSession:
        if self._session is None:
            self._session = P2PSession(
                settings=_settings(),
                on_binary=self._on_binary,
                pin_store=self._pin_store or PeerPinStore(),
            )
        self._session.on_message = self._on_message
        self._session.on_binary = self._on_binary
        return self._session

    def _on_binary(self, channel: str, data: bytes) -> None:
        """Tunnel frames arrive here; anything else is ignored."""
        if channel != "tunnel" or self._bridge is None:
            return
        try:
            self._bridge.handle_binary(data)
        except Exception as exc:  # noqa: BLE001 - a bad frame must not kill the session
            logger.warning("P2P tunnel frame rejected: %s", exc)

    def _allowed(self, action: str, details: dict[str, Any], confirm: ConfirmCallback | None) -> bool:
        callback = confirm or self._confirm
        if callback is None:
            logger.warning("P2P action %s refused: no confirmation callback", action)
            return False
        try:
            return bool(callback(action, details))
        except Exception as exc:  # noqa: BLE001 - refusal is always safe
            logger.warning("P2P confirmation failed: %s", exc)
            return False

    def _on_message(self, channel: str, payload: dict[str, Any]) -> None:
        self._incoming.append({"channel": channel, "payload": payload})
        if channel != "control":
            return
        if str(payload.get("action", "")) != "input":
            return
        with self._pending_lock:
            if len(self._pending_controls) >= 32:  # bounded queue; never auto-apply
                self._pending_controls.pop(0)
            self._pending_controls.append(
                {"action": "remote_input", "details": dict(payload)}
            )

    def _tunnel_event(self, kind: str, details: dict[str, Any]) -> None:
        with self._pending_lock:
            if len(self._tunnel_events) >= 32:
                self._tunnel_events.pop(0)
            self._tunnel_events.append({"event": kind, **details})

    def pending_controls(self) -> list[dict[str, Any]]:
        """Queued remote control requests. Nothing here runs until approved."""
        with self._pending_lock:
            return [dict(item) for item in self._pending_controls]

    def approve_next_control(self, confirm: ConfirmCallback | None = None) -> dict[str, Any]:
        """Apply the oldest queued control request only after explicit approval."""
        with self._pending_lock:
            if not self._pending_controls:
                return {
                    "ok": False,
                    "code": "no_pending",
                    "error": "No pending control request",
                }
            item = dict(self._pending_controls[0])
        action = str(item.get("action") or "remote_input")
        details = dict(item.get("details") or {})
        if not self._allowed(action, details, confirm):
            return {"ok": False, "code": "denied", "error": "Owner did not allow control"}
        try:
            from app.services.remote_service import InputAdapter

            events = details.get("events")
            if isinstance(events, list):
                InputAdapter().apply(events)
            with self._pending_lock:
                if self._pending_controls:
                    self._pending_controls.pop(0)
            return {"ok": True, "action": action}
        except Exception as exc:  # noqa: BLE001
            return _error(exc)

    def deny_next_control(self) -> dict[str, Any]:
        with self._pending_lock:
            if not self._pending_controls:
                return {
                    "ok": False,
                    "code": "no_pending",
                    "error": "No pending control request",
                }
            self._pending_controls.pop(0)
        return {"ok": True}

    @staticmethod
    def _enabled() -> bool:
        cfg = _settings().get("p2p", {})
        return bool(isinstance(cfg, dict) and cfg.get("enabled", False))

    # -- public API ----------------------------------------------------

    def start_tunnel(
        self, target: str = "phone", confirm: ConfirmCallback | None = None
    ) -> dict[str, Any]:
        """Bind the loopback tunnel listener after an explicit owner approval."""
        if not self._enabled():
            return {"ok": False, "code": "disabled", "error": "Internet P2P is disabled"}
        name = str(target or "phone").strip()
        if name not in TUNNEL_TARGETS:
            return {
                "ok": False,
                "code": "tunnel_target_unknown",
                "error": "Tunnel target is not allowlisted",
            }
        if not self._allowed("tunnel", {"target": name}, confirm):
            return {"ok": False, "code": "denied", "error": "Owner did not allow the tunnel"}
        cfg = _settings().get("p2p", {})
        tunnel = cfg.get("tunnel", {}) if isinstance(cfg, dict) else {}
        if not isinstance(tunnel, dict):
            tunnel = {}
        try:
            session = self._session_obj()
            self._run(session.wait_channel_open("tunnel", timeout=10.0))
            self._bridge = TunnelBridge(
                session,
                remote_target=name,
                port=int(tunnel.get("port", TUNNEL_PORT)),
                offerer=self._offerer,
                max_streams=int(tunnel.get("max_streams", 8)),
                idle_timeout=float(tunnel.get("idle_seconds", 180)),
                on_event=self._tunnel_event,
            )
            port = self._run(self._bridge.start(name))
            self._bridge_target = name
            return {"ok": True, "port": port, "target": name}
        except Exception as exc:  # noqa: BLE001
            self._bridge = None
            return _error(exc)

    def stop_tunnel(self) -> dict[str, Any]:
        bridge, self._bridge = self._bridge, None
        self._bridge_target = ""
        if bridge is not None:
            try:
                self._run(bridge.stop(), timeout=10.0)
            except Exception as exc:  # noqa: BLE001
                return _error(exc)
        return {"ok": True}

    def tunnel_status(self) -> dict[str, Any]:
        bridge = self._bridge
        return {
            "ok": True,
            "listening": bool(bridge is not None and bridge.listening),
            "port": bridge.bound_port if bridge is not None else 0,
            "target": self._bridge_target,
            "streams": bridge.active_streams if bridge is not None else 0,
            "events": list(self._tunnel_events[-8:]),
        }

    def status(self) -> dict[str, Any]:
        cfg = _settings().get("p2p", {})
        if not isinstance(cfg, dict):
            cfg = {}
        turn = cfg.get("turn", {})
        relay = bool(isinstance(turn, dict) and turn.get("enabled") and turn.get("host"))
        state = self._session.state if self._session is not None else "new"
        return {
            "ok": True,
            "enabled": bool(cfg.get("enabled", False)),
            "state": state,
            "connected": state == "connected",
            "relay": relay,
            "device_id": self._session.identity.device_id if self._session is not None else "",
            "peer_device_id": str(getattr(self._session, "peer_device_id", "") or ""),
            "peer_fingerprint": str(getattr(self._session, "peer_fingerprint", "") or ""),
            "sas": str(getattr(self._session, "short_auth_string", "") or ""),
            "incoming": len(self._incoming),
            "pending_controls": len(self.pending_controls()),
            "tunnel": self.tunnel_status(),
        }

    def create_offer(self) -> dict[str, Any]:
        if not self._enabled():
            return {"ok": False, "code": "disabled", "error": "Internet P2P is disabled"}
        try:
            payload = self._run(self._session_obj().create_offer())
            self._offerer = True
            return {"ok": True, "payload": payload}
        except Exception as exc:  # noqa: BLE001
            return _error(exc)

    def accept_offer(self, text: str) -> dict[str, Any]:
        if not self._enabled():
            return {"ok": False, "code": "disabled", "error": "Internet P2P is disabled"}
        try:
            answer = self._run(self._session_obj().accept_offer(str(text or "")))
            self._offerer = False
            return {"ok": True, "payload": answer}
        except Exception as exc:  # noqa: BLE001
            return _error(exc)

    def accept_answer(self, text: str) -> dict[str, Any]:
        if not self._enabled():
            return {"ok": False, "code": "disabled", "error": "Internet P2P is disabled"}
        try:
            self._run(self._session_obj().accept_answer(str(text or "")))
            return {"ok": True, "state": self._session_obj().state}
        except Exception as exc:  # noqa: BLE001
            return _error(exc)

    # -- optional WSS helper ------------------------------------------

    def helper_create_offer(
        self, url: str, room: str, timeout: float = 120.0
    ) -> dict[str, Any]:
        """Create an offer, exchange it through the helper, accept the answer."""
        if not self._enabled():
            return {"ok": False, "code": "disabled", "error": "Internet P2P is disabled"}
        try:
            from custom.tools.p2p_helper import helper_create_offer

            session = self._session_obj()
            offer = self._run(session.create_offer())
            self._offerer = True
            answer = self._run(
                helper_create_offer(str(url), str(room), offer, timeout=timeout),
                timeout=timeout + 15.0,
            )
            self._run(session.accept_answer(answer))
            return {"ok": True, "state": session.state}
        except Exception as exc:  # noqa: BLE001
            return _error(exc)

    def helper_accept_offer(
        self, url: str, room: str, timeout: float = 120.0
    ) -> dict[str, Any]:
        """Wait for an offer through the helper and return a signed answer."""
        if not self._enabled():
            return {"ok": False, "code": "disabled", "error": "Internet P2P is disabled"}
        try:
            from custom.tools.p2p_helper import helper_accept_offer

            session = self._session_obj()
            self._offerer = False

            async def _answer(offer_text: str) -> str:
                return await session.accept_offer(offer_text)

            answer = self._run(
                helper_accept_offer(str(url), str(room), _answer, timeout=timeout),
                timeout=timeout + 15.0,
            )
            return {"ok": True, "answer": answer, "state": session.state}
        except Exception as exc:  # noqa: BLE001
            return _error(exc)

    def send_chat(self, text: str, confirm: ConfirmCallback | None = None) -> dict[str, Any]:
        details = {"text": str(text or "")[:200]}
        if not self._allowed("chat", details, confirm):
            return {"ok": False, "code": "denied", "error": "Owner did not allow chat"}
        try:
            self._session_obj().send("chat", {"text": str(text or "")})
            return {"ok": True}
        except Exception as exc:  # noqa: BLE001
            return _error(exc)

    def send_file(self, path: str | Path, confirm: ConfirmCallback | None = None) -> dict[str, Any]:
        source = Path(path).expanduser()
        details = {"name": source.name, "path": str(source)}
        if not self._allowed("file_send", details, confirm):
            return {"ok": False, "code": "denied", "error": "Owner did not allow file transfer"}
        try:
            chunks = list(chunk_file(source, source.name + str(source.stat().st_size)))
            for frame in chunks:
                self._session_obj().send("files", {"frame": base64.b64encode(frame).decode("ascii")})
            return {"ok": True, "chunks": len(chunks)}
        except Exception as exc:  # noqa: BLE001
            return _error(exc)

    def screen_frame(self, confirm: ConfirmCallback | None = None) -> dict[str, Any]:
        """Capture one JPEG frame and send it on the `screen` channel."""
        if not self._allowed("screen_view", {}, confirm):
            return {"ok": False, "code": "denied", "error": "Owner did not allow screen view"}
        try:
            from app.services.remote_service import ScreenAdapter

            frame = ScreenAdapter().capture()
            self._session_obj().send(
                "screen",
                {
                    "type": "frame",
                    "data_b64": base64.b64encode(frame.data).decode("ascii"),
                    "media_type": frame.media_type,
                    "width": frame.width,
                    "height": frame.height,
                },
            )
            return {"ok": True, "width": frame.width, "height": frame.height}
        except Exception as exc:  # noqa: BLE001
            return _error(exc)

    def revoke(self, device_id: str) -> bool:
        """Close the live session and forget the pin when the peer is revoked."""
        if not device_id:
            return False
        handled = False
        session = self._session
        if session is not None and str(getattr(session, "peer_device_id", "")) == str(device_id):
            self.close()
            # An explicit revoke is also an unpair: a repaired phone may generate
            # a new P-256 key and must not be locked out by the old pin.
            if isinstance(session, P2PSession):
                session.clear_peer_pin()
            handled = True
        # The pin also has to go when the app was restarted and no live session
        # exists yet; otherwise the repaired device is rejected on next pairing.
        pin_store = self._pin_store or PeerPinStore()
        if str(pin_store.load().get("device_id") or "") == str(device_id):
            pin_store.clear()
            handled = True
        return handled

    def close(self) -> dict[str, Any]:
        try:
            bridge, self._bridge = self._bridge, None
            if bridge is not None:
                try:
                    self._run(bridge.stop(), timeout=10.0)
                except Exception:  # noqa: BLE001 - shutdown must not raise
                    pass
            self._bridge_target = ""
            if self._session is not None:
                self._run(self._session.close(), timeout=10.0)
            if self._loop is not None and self._loop.is_running():
                self._loop.call_soon_threadsafe(self._loop.stop)
            self._loop = None
            self._thread = None
            return {"ok": True}
        except Exception as exc:  # noqa: BLE001
            return _error(exc)


_service: P2PService | None = None
_service_lock = threading.Lock()


def get_p2p_service() -> P2PService:
    """Process-wide singleton. Never auto-connects."""
    global _service
    with _service_lock:
        if _service is None:
            _service = P2PService()
        return _service


def peek_p2p_service() -> P2PService | None:
    """Return the singleton only if it already exists (never creates one)."""
    with _service_lock:
        return _service


def reset_p2p_service() -> None:
    global _service
    with _service_lock:
        if _service is not None:
            try:
                _service.close()
            except Exception:  # noqa: BLE001
                pass
        _service = None


__all__ = ["P2PService", "get_p2p_service", "peek_p2p_service", "reset_p2p_service"]
