"""Local HTTP bridge for the Tauri + React desktop UI.

The PySide6 app and the new Tauri UI share the same Python services. The
Tauri shell starts this module as a localhost-only sidecar with a random
bearer token:

    python -m app.bridge_server --port 0 --token <hex> --parent-pid <pid>

It prints ``MAYA_BRIDGE_READY <port> <token>`` once the socket is listening.
Every ``/api/*`` request must carry ``Authorization: Bearer <token>``. Nothing
here binds to a public interface, and responses never include secrets (PINs,
API keys, raw settings values beyond the safe whitelist).
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import hmac
import io
import json
import platform
import secrets
import socket
import threading
import time
from collections.abc import Callable, Iterator
from typing import Any

import psutil
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse

from app import __version__

BRIDGE_SERVICE = "maya-bridge"

# Keys the Tauri settings screens may read. Everything else in settings.yaml
# (private paths, API config) stays on the Python side.
SAFE_SETTINGS_DEFAULTS: dict[str, Any] = {
    "ui.theme": "system",
    "ui.close_to_tray": True,
    "ui.minimize_to_tray": True,
    "ui.start_minimized": False,
    "ui.confirm_destructive": True,
    "engine.enabled": True,
    "engine.model": "",
    "engine.host": "http://localhost:8080",
    "engine.hardware": "auto",
    "cloud.enabled": True,
    "cloud.system_prompt": "",
    "server.enabled": True,
    "server.auto_start": False,
    "server.host": "0.0.0.0",
    "server.port": 8420,
    "language": "tanglish",
    "voice.tts.engine": "auto",
    "voice.tts.volume": 100,
}

TEACHER_CONTENT: dict[str, Any] = {
    "daily_word": {
        "word": "serendipity",
        "meaning": "Finding something good without looking for it.",
        "example": "Meeting my best friend on the train was pure serendipity.",
    },
    "grammar": [
        {
            "title": "Present perfect vs. past simple",
            "tip": "Use past simple with a finished time (yesterday, last week). "
            "Use present perfect when the time is not finished or the result matters now.",
            "example": "I saw him yesterday. / I have seen him today.",
        },
        {
            "title": "Articles: a / an / the",
            "tip": "Use 'a/an' for something mentioned for the first time, "
            "'the' when both people know which one.",
            "example": "I bought a book. The book was really useful.",
        },
        {
            "title": "Question word order",
            "tip": "Put the helping verb before the subject in questions.",
            "example": "Where are you going? (not 'Where you are going?')",
        },
    ],
    "pronunciation": [
        {
            "title": "The /v/ and /w/ sounds",
            "tip": "For /v/, touch your top teeth to your bottom lip. "
            "For /w/, round your lips without touching your teeth.",
            "example": "vest vs. west, vine vs. wine",
        },
        {
            "title": "Word stress",
            "tip": "Stress the first syllable in most two-syllable nouns.",
            "example": "PRE-sent (noun) vs. pre-SENT (verb)",
        },
        {
            "title": "Silent letters",
            "tip": "Don't pronounce 'k' before 'n' and 'b' after 'm'.",
            "example": "knife, know, comb, lamb",
        },
    ],
    "idioms": [
        {
            "title": "Break the ice",
            "meaning": "Start a conversation in a social situation.",
            "example": "He told a joke to break the ice.",
        },
        {
            "title": "On the same page",
            "meaning": "Agreeing about what is happening or planned.",
            "example": "Let's make sure we're on the same page before we start.",
        },
        {
            "title": "Piece of cake",
            "meaning": "Something very easy to do.",
            "example": "The test was a piece of cake.",
        },
    ],
    "conversation": [
        "Tell me about your favourite place in your city.",
        "What did you do last weekend?",
        "Describe a skill you would like to learn and why.",
        "How do you usually start your morning?",
    ],
}


def _sse(payload: dict[str, Any]) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


def _top_processes(limit: int = 5) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for proc in psutil.process_iter(["pid", "name", "memory_percent"]):
        try:
            info = proc.info
            memory = info.get("memory_percent")
            rows.append(
                {
                    "pid": int(info.get("pid") or 0),
                    "name": str(info.get("name") or "unknown"),
                    "memory_percent": round(float(memory), 1) if memory is not None else 0.0,
                }
            )
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
    rows.sort(key=lambda item: item["memory_percent"], reverse=True)
    return rows[:limit]


def _safe_error(exc: Exception) -> str:
    return str(exc).strip() or type(exc).__name__


class BridgeState:
    """Lazy holders for the existing Python services."""

    def __init__(self, token: str) -> None:
        self.token = token
        self._lock = threading.RLock()
        self._settings: Any = None
        self._monitor: Any = None
        self._chat: Any = None
        self._voice: Any = None
        self._security: Any = None
        self._teacher: Any = None
        self._phone_stats_registered = False
        self._owns_server = False
        self._native_import_error = ""

    # -- services ------------------------------------------------------
    @property
    def settings(self) -> Any:
        if self._settings is None:
            from app.settings_repository import SettingsRepository

            self._settings = SettingsRepository()
        return self._settings

    def monitor(self) -> Any:
        if self._monitor is None:
            from app.services.monitor_service import MonitorAdapter

            self._monitor = MonitorAdapter()
        return self._monitor

    def chat(self) -> Any:
        if self._chat is None:
            from app.services.chat_service import ChatService
            from app.services.cloud_service import CloudAdapter
            from app.services.engine_service import EngineAdapter

            engine: Any = EngineAdapter()
            try:
                from custom.intelligence_bridge import (
                    IntelligenceBridge,
                    IntelligentEngineAdapter,
                )

                bridge = IntelligenceBridge()
                if bridge.available:
                    engine = IntelligentEngineAdapter(bridge, fallback_engine=engine)
            except Exception:  # noqa: BLE001 - plain engine is a fine fallback
                pass
            self._chat = ChatService(
                engine,
                cloud=CloudAdapter(settings=self.settings),
                settings=self.settings,
            )
        return self._chat

    def voice(self) -> Any:
        if self._voice is None:
            from app.services.voice_service import VoiceAdapter

            self._voice = VoiceAdapter()
        return self._voice

    def security(self) -> Any:
        if self._security is None:
            from app.services.security_service import SecurityService

            self._security = SecurityService()
        return self._security

    def teacher(self) -> Any:
        if self._teacher is None:
            from app.services.teacher_service import TeacherService

            self._teacher = TeacherService()
        return self._teacher

    # -- native --------------------------------------------------------
    def _native(self) -> Any:
        try:
            from custom.tools import native_bridge

            return native_bridge
        except Exception as exc:  # noqa: BLE001 - surface through error payload
            self._native_import_error = _safe_error(exc)
            raise

    def native_status(self) -> dict[str, Any]:
        try:
            return self._native().native_status()
        except Exception as exc:  # noqa: BLE001
            return {
                "disabled": True,
                "dir": "",
                "python": {"name": "Python", "available": True, "active": True},
                "rust": {
                    "name": "Rust core",
                    "available": False,
                    "active": False,
                    "detail": f"native bridge unavailable: {_safe_error(exc)}",
                },
                "cpp": {
                    "name": "C++ audio core",
                    "available": False,
                    "active": False,
                    "detail": f"native bridge unavailable: {_safe_error(exc)}",
                },
            }

    def native_self_test(self) -> dict[str, Any]:
        try:
            return self._native().run_self_test()
        except Exception as exc:  # noqa: BLE001
            return {
                "ok": False,
                "disabled": True,
                "summary": f"Native self-test could not run: {_safe_error(exc)}",
                "rust": {"available": False, "passed": None},
                "cpp": {"available": False, "passed": None},
            }

    def native_reset(self) -> dict[str, Any]:
        try:
            self._native().reset_native()
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": _safe_error(exc), "status": self.native_status()}
        return {"ok": True, "status": self.native_status()}

    # -- monitor -------------------------------------------------------
    def monitor_snapshot(self) -> dict[str, Any]:
        if not self._phone_stats_registered:
            self._phone_stats_registered = True
            try:
                from app.services.server_service import register_token_store_phone_stats

                register_token_store_phone_stats()
            except Exception:  # noqa: BLE001 - phone stats are optional
                pass
        snapshot = self.monitor().snapshot()
        try:
            snapshot["top_processes"] = _top_processes(5)
        except Exception:  # noqa: BLE001 - process list is best effort
            snapshot["top_processes"] = []
        return snapshot

    # -- settings ------------------------------------------------------
    def get_settings(self) -> dict[str, Any]:
        repo = self.settings
        values: dict[str, Any] = {}
        for key, default in SAFE_SETTINGS_DEFAULTS.items():
            try:
                values[key] = repo.get(key, default)
            except Exception:  # noqa: BLE001 - a corrupt key uses its default
                values[key] = default
        cloud_configured = False
        try:
            from app.services.cloud_service import CloudAdapter

            cloud_configured = bool(CloudAdapter(settings=repo).configured)
        except Exception:  # noqa: BLE001
            cloud_configured = False
        return {
            "values": values,
            "cloud_configured": cloud_configured,
            "path": str(getattr(repo, "path", "")),
        }

    def update_settings(self, changes: dict[str, Any]) -> dict[str, Any]:
        from app.settings_repository import SettingsError

        if not isinstance(changes, dict) or not changes:
            raise SettingsError("No settings changes supplied.")
        unknown = [key for key in changes if key not in SAFE_SETTINGS_DEFAULTS]
        if unknown:
            raise SettingsError(f"Setting is not editable here: {', '.join(sorted(unknown))}")
        self.settings.update(changes)
        return self.get_settings()

    # -- chat ----------------------------------------------------------
    def chat_payload(self) -> dict[str, Any]:
        chat = self.chat()
        try:
            from app.services.chat_service import PERSONA_LABELS

            labels = dict(PERSONA_LABELS)
        except Exception:  # noqa: BLE001
            labels = {"maya": "Maya", "teacher": "English Teacher"}
        return {
            "messages": chat.messages(),
            "persona": chat.persona,
            "personas": labels,
            "model": chat.model,
            "engine_enabled": chat.engine_enabled,
            "cloud_enabled": chat.cloud_enabled,
            "cloud_configured": chat.cloud_configured,
            "cloud_model": chat.cloud_model,
        }

    def chat_events(self, message: str, persona: str | None = None) -> Iterator[str]:
        try:
            chat = self.chat()
            if persona and persona != chat.persona:
                chat.set_persona(persona)
            for chunk in chat.stream(message):
                if chunk:
                    yield _sse({"type": "chunk", "text": str(chunk)})
            yield _sse({"type": "done", "chat": self.chat_payload()})
        except Exception as exc:  # noqa: BLE001 - always send a readable error event
            yield _sse({"type": "error", "message": _safe_error(exc)})

    # -- voice ---------------------------------------------------------
    def voice_status(self) -> dict[str, Any]:
        status = self.voice().status()
        status["native"] = self.native_status()
        return status

    # -- phone server --------------------------------------------------
    @staticmethod
    def _paired_devices() -> list[dict[str, Any]]:
        devices: list[dict[str, Any]] = []
        try:
            from custom.server.auth import TokenStore

            for device in TokenStore().list_active():
                devices.append(
                    {
                        "device_id": getattr(device, "device_id", ""),
                        "name": getattr(device, "name", "Phone"),
                        "battery_percent": getattr(device, "phone_battery_percent", None),
                        "last_seen": getattr(device, "last_seen", None),
                    }
                )
        except Exception:  # noqa: BLE001 - token store is optional
            pass
        return devices

    def phone_status(self) -> dict[str, Any]:
        from app import services as app_services  # noqa: F401 - package marker
        from app.services import server_service

        service = getattr(server_service, "_SHARED_SERVICE", None)
        running = bool(service is not None and service.running)
        repo = self.settings
        host = str(repo.get("server.host", "0.0.0.0") or "0.0.0.0")
        port = int(repo.get("server.port", 8420) or 8420)
        lan = ""
        if running and service is not None:
            host = str(service.host or host)
            port = int(service.bound_port or service.port or port)
            try:
                lan = str(service.services.host or "")
            except Exception:  # noqa: BLE001
                lan = ""
            if not lan:
                from app.services.server_service import lan_ip

                lan = lan_ip()
        else:
            try:
                from app.services.server_service import lan_ip

                lan = lan_ip()
            except Exception:  # noqa: BLE001
                lan = ""
        display_host = lan or ("127.0.0.1" if host in {"0.0.0.0", "::", ""} else host)
        return {
            "running": running,
            "host": host,
            "port": port,
            "lan_ip": lan,
            "url": f"http://{display_host}:{port}",
            "enabled": bool(repo.get("server.enabled", True)),
            "auto_start": bool(repo.get("server.auto_start", False)),
            "devices": self._paired_devices(),
        }

    def start_phone_server(self, timeout: float = 15.0) -> dict[str, Any]:
        from app.services.server_service import shared_server_service

        service = shared_server_service()
        if not service.running:
            service.start(timeout=timeout)
            self._owns_server = True
        return self.phone_status()

    def stop_phone_server(self) -> dict[str, Any]:
        from app.services.server_service import stop_shared_server

        stop_shared_server()
        self._owns_server = False
        return self.phone_status()

    def phone_pin(self) -> dict[str, Any]:
        from app.services import server_service

        service = getattr(server_service, "_SHARED_SERVICE", None)
        if service is None or not service.running:
            raise RuntimeError("Start the phone server first.")
        pin, expires_at = service.pairing.generate_pin()
        ttl = max(1, int(expires_at - time.time()))
        return {"pin": pin, "expires_in": ttl, "expires_at": int(expires_at)}

    def phone_qr(self) -> dict[str, Any]:
        from app.services import server_service

        service = getattr(server_service, "_SHARED_SERVICE", None)
        if service is None or not service.running:
            raise RuntimeError("Start the phone server first.")
        import qrcode

        host = service.services.host or ""
        try:
            from app.services.server_service import lan_ip

            host = lan_ip() or host
        except Exception:  # noqa: BLE001
            pass
        port = int(service.bound_port or service.port)
        laptop_name = socket.gethostname() or "Maya-Laptop"
        payload = service.pairing.generate_qr(host, port, laptop_name)
        image = qrcode.make(json.dumps(payload, separators=(",", ":")))
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        expires = service.pairing.qr_expires_at()
        ttl = max(1, int((expires - time.time()) if expires else 120))
        return {
            "png_base64": base64.b64encode(buffer.getvalue()).decode("ascii"),
            "expires_in": ttl,
            "host": host,
            "port": port,
        }

    # -- security ------------------------------------------------------
    def security_status(self) -> dict[str, Any]:
        security = self.security()
        status = security.status()
        alerts = security.alerts()[:10]
        voiceprint_enrolled = False
        face_available = False
        try:
            voiceprint_enrolled = bool(security.voiceprint_enrolled())
        except Exception:  # noqa: BLE001 - biometrics are optional
            voiceprint_enrolled = False
        try:
            face_available = bool(security.face_available())
        except Exception:  # noqa: BLE001 - biometrics are optional
            face_available = False
        return {
            "status": status,
            "alerts": alerts,
            "pin_set": bool(status.get("pin_set")),
            "locked": bool(status.get("locked")),
            "voiceprint_enrolled": voiceprint_enrolled,
            "face_available": face_available,
        }

    # -- teacher -------------------------------------------------------
    def teacher_payload(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"content": TEACHER_CONTENT, "progress": {}}
        try:
            from custom.tools.teacher_service import LEVELS, TOPICS

            payload["topics"] = list(TOPICS)
            payload["levels"] = list(LEVELS)
        except Exception:  # noqa: BLE001
            payload["topics"] = ["Vocabulary", "Grammar", "Pronunciation", "Idioms", "Conversation"]
            payload["levels"] = ["Beginner", "Intermediate", "Advanced"]
        try:
            payload["progress"] = self.teacher().get_progress()
        except Exception:  # noqa: BLE001 - progress is optional
            payload["progress"] = {}
        return payload

    # -- diagnostics ---------------------------------------------------
    def diagnostics(self) -> dict[str, Any]:
        from app import paths

        log_tail: list[str] = []
        try:
            log_path = paths.app_log_path()
            if log_path.is_file():
                lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
                log_tail = lines[-30:]
        except Exception:  # noqa: BLE001
            log_tail = []
        return {
            "app_version": __version__,
            "python": platform.python_version(),
            "platform": platform.platform(),
            "native": self.native_status(),
            "paths": {
                "settings": str(self.settings.path),
                "logs": str(paths.logs_dir()),
            },
            "log_tail": log_tail,
        }

    # -- lifecycle -----------------------------------------------------
    def shutdown(self) -> None:
        if self._owns_server:
            try:
                from app.services.server_service import stop_shared_server

                stop_shared_server()
            except Exception:  # noqa: BLE001
                pass
            self._owns_server = False


def create_app(state: BridgeState) -> FastAPI:
    app = FastAPI(title="Maya AI Bridge", version=__version__, docs_url=None, redoc_url=None)
    app.state.bridge = state

    @app.middleware("http")
    async def _require_token(request: Request, call_next: Callable[[Request], Any]) -> Any:
        if request.url.path.startswith("/api/") and request.method != "OPTIONS":
            header = request.headers.get("authorization", "")
            token = (
                header[7:].strip()
                if header.lower().startswith("bearer ")
                else request.headers.get("x-maya-token", "")
            )
            if not token or not hmac.compare_digest(token, state.token):
                return JSONResponse(
                    {"detail": "Invalid or missing bridge token"}, status_code=401
                )
        return await call_next(request)

    # Outermost middleware so preflight and error responses carry CORS headers.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {"ok": True, "service": BRIDGE_SERVICE, "version": __version__}

    @app.get("/api/health")
    def api_health() -> dict[str, Any]:
        return {
            "ok": True,
            "bridge": "online",
            "version": __version__,
            "python": platform.python_version(),
            "platform": platform.system(),
        }

    @app.get("/api/native/status")
    def native_status() -> dict[str, Any]:
        return state.native_status()

    @app.post("/api/native/selftest")
    def native_selftest() -> dict[str, Any]:
        return state.native_self_test()

    @app.post("/api/native/reset")
    def native_reset() -> dict[str, Any]:
        return state.native_reset()

    @app.get("/api/monitor")
    def monitor() -> dict[str, Any]:
        try:
            return state.monitor_snapshot()
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=500, detail=_safe_error(exc)) from exc

    @app.get("/api/settings")
    def get_settings() -> dict[str, Any]:
        try:
            return state.get_settings()
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=500, detail=_safe_error(exc)) from exc

    @app.post("/api/settings")
    async def post_settings(request: Request) -> dict[str, Any]:
        try:
            body = await request.json()
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=400, detail="Invalid JSON body") from exc
        changes = body.get("changes") if isinstance(body, dict) else None
        if not isinstance(changes, dict):
            raise HTTPException(status_code=400, detail="Expected a 'changes' object.")
        from app.settings_repository import SettingsError

        try:
            return state.update_settings(changes)
        except SettingsError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=500, detail=_safe_error(exc)) from exc

    @app.get("/api/chat")
    def get_chat() -> dict[str, Any]:
        try:
            return state.chat_payload()
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=500, detail=_safe_error(exc)) from exc

    @app.post("/api/chat")
    async def post_chat(request: Request) -> StreamingResponse:
        try:
            body = await request.json()
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=400, detail="Invalid JSON body") from exc
        if not isinstance(body, dict):
            raise HTTPException(status_code=400, detail="Expected a JSON object.")
        message = str(body.get("message") or "").strip()
        if not message:
            raise HTTPException(status_code=400, detail="Message is empty.")
        persona = body.get("persona")
        persona = str(persona) if isinstance(persona, str) and persona else None
        return StreamingResponse(
            state.chat_events(message, persona),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
            },
        )

    @app.post("/api/chat/cancel")
    def chat_cancel() -> dict[str, Any]:
        try:
            state.chat().cancel()
        except Exception:  # noqa: BLE001
            pass
        return {"ok": True}

    @app.post("/api/chat/persona")
    async def chat_persona(request: Request) -> dict[str, Any]:
        try:
            body = await request.json()
            persona = str((body or {}).get("persona") or "")
            state.chat().set_persona(persona)
            return state.chat_payload()
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=400, detail=_safe_error(exc)) from exc

    @app.post("/api/chat/new")
    def chat_new() -> dict[str, Any]:
        try:
            state.chat().new_chat()
            return state.chat_payload()
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=500, detail=_safe_error(exc)) from exc

    @app.get("/api/voice/status")
    def voice_status() -> dict[str, Any]:
        try:
            return state.voice_status()
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=500, detail=_safe_error(exc)) from exc

    @app.post("/api/voice/listen")
    async def voice_listen(request: Request) -> dict[str, Any]:
        try:
            body = await request.json()
        except Exception:
            body = {}
        if not isinstance(body, dict):
            body = {}
        seconds = body.get("seconds")
        lang = body.get("lang")
        try:
            text = await asyncio.to_thread(
                state.voice().listen_once,
                int(seconds) if seconds is not None else None,
                str(lang) if lang else None,
            )
            return {"text": text}
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=503, detail=_safe_error(exc)) from exc

    @app.post("/api/voice/speak")
    async def voice_speak(request: Request) -> dict[str, Any]:
        try:
            body = await request.json()
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=400, detail="Invalid JSON body") from exc
        if not isinstance(body, dict):
            raise HTTPException(status_code=400, detail="Expected a JSON object.")
        text = str(body.get("text") or "").strip()
        if not text:
            raise HTTPException(status_code=400, detail="Text is empty.")
        lang = str(body.get("lang") or "english")
        try:
            message = await asyncio.to_thread(state.voice().speak, text, lang)
            return {"message": message}
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=503, detail=_safe_error(exc)) from exc

    @app.post("/api/voice/stop")
    def voice_stop() -> dict[str, Any]:
        try:
            return {"stopped": bool(state.voice().stop_speaking())}
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=500, detail=_safe_error(exc)) from exc

    @app.get("/api/phone/status")
    def phone_status() -> dict[str, Any]:
        try:
            return state.phone_status()
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=500, detail=_safe_error(exc)) from exc

    @app.post("/api/phone/start")
    def phone_start() -> dict[str, Any]:
        try:
            return state.start_phone_server()
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=500, detail=_safe_error(exc)) from exc

    @app.post("/api/phone/stop")
    def phone_stop() -> dict[str, Any]:
        try:
            return state.stop_phone_server()
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=500, detail=_safe_error(exc)) from exc

    @app.post("/api/phone/pin")
    def phone_pin() -> dict[str, Any]:
        try:
            return state.phone_pin()
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=409, detail=_safe_error(exc)) from exc

    @app.post("/api/phone/qr")
    def phone_qr() -> dict[str, Any]:
        try:
            return state.phone_qr()
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=409, detail=_safe_error(exc)) from exc

    @app.get("/api/security/status")
    def security_status() -> dict[str, Any]:
        try:
            return state.security_status()
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=500, detail=_safe_error(exc)) from exc

    @app.post("/api/security/lock")
    def security_lock() -> dict[str, Any]:
        try:
            security = state.security()
            message = security.lock()
            return {"message": message, "status": state.security_status()}
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=500, detail=_safe_error(exc)) from exc

    @app.post("/api/security/unlock")
    async def security_unlock(request: Request) -> dict[str, Any]:
        try:
            body = await request.json()
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=400, detail="Invalid JSON body") from exc
        pin = str((body or {}).get("pin") or "")
        try:
            security = state.security()
            message = security.verify_pin(pin)
            unlocked = not security.session_locked()
            return {"message": message, "unlocked": unlocked, "status": state.security_status()}
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=500, detail=_safe_error(exc)) from exc

    @app.post("/api/security/set-pin")
    async def security_set_pin(request: Request) -> dict[str, Any]:
        try:
            body = await request.json()
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=400, detail="Invalid JSON body") from exc
        if not isinstance(body, dict):
            raise HTTPException(status_code=400, detail="Expected a JSON object.")
        pin = str(body.get("pin") or "")
        old_pin = body.get("old_pin")
        try:
            security = state.security()
            message = security.set_pin(pin, str(old_pin) if old_pin else None)
            return {"message": message, "status": state.security_status()}
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=500, detail=_safe_error(exc)) from exc

    @app.get("/api/teacher")
    def teacher() -> dict[str, Any]:
        try:
            return state.teacher_payload()
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=500, detail=_safe_error(exc)) from exc

    @app.get("/api/diagnostics")
    def diagnostics() -> dict[str, Any]:
        try:
            return state.diagnostics()
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=500, detail=_safe_error(exc)) from exc

    return app


# ── CLI / sidecar entry point ──────────────────────────────────────────────


def _watch_parent(pid: int, server: uvicorn.Server) -> None:
    def watch() -> None:
        while True:
            time.sleep(2.0)
            if not psutil.pid_exists(pid):
                server.should_exit = True
                return
            try:
                proc = psutil.Process(pid)
                if proc.status() == psutil.STATUS_ZOMBIE:
                    server.should_exit = True
                    return
            except psutil.NoSuchProcess:
                server.should_exit = True
                return
            except Exception:  # noqa: BLE001 - access denied means it exists
                continue

    threading.Thread(target=watch, name="maya-bridge-watchdog", daemon=True).start()


def run_server(port: int = 0, token: str | None = None, parent_pid: int | None = None) -> int:
    """Serve the bridge until stopped.

    Prints ``MAYA_BRIDGE_READY <port> <token>`` once listening. The token is
    either the caller-supplied one or a fresh random value, so the Tauri shell
    can let Python generate it (and keep it out of process arguments).
    """
    resolved_token = token or secrets.token_hex(24)
    state = BridgeState(resolved_token)
    app = create_app(state)
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("127.0.0.1", int(port)))
    sock.listen(128)
    actual_port = int(sock.getsockname()[1])
    config = uvicorn.Config(app, log_level="warning", access_log=False, lifespan="off")
    server = uvicorn.Server(config)

    async def _main() -> None:
        task = asyncio.create_task(server.serve(sockets=[sock]))
        while not server.started and not task.done():
            await asyncio.sleep(0.02)
        if task.done():
            await task
            return
        print(f"MAYA_BRIDGE_READY {actual_port} {resolved_token}", flush=True)
        if parent_pid:
            _watch_parent(parent_pid, server)
        await task

    try:
        asyncio.run(_main())
    finally:
        state.shutdown()
        try:
            sock.close()
        except OSError:
            pass
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="maya-bridge", description="Maya AI local UI bridge")
    parser.add_argument("--port", type=int, default=0, help="127.0.0.1 port (0 = pick a free port)")
    parser.add_argument("--token", default="", help="bearer token for /api/* requests")
    parser.add_argument("--parent-pid", type=int, default=0, help="exit when this process disappears")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    return run_server(port=args.port, token=args.token or None, parent_pid=args.parent_pid or None)


if __name__ == "__main__":
    raise SystemExit(main())
