"""Loopback server for the embedded World Explorer (React + Cesium) page.

The built frontend lives in ``app/world_explorer`` inside the packaged app and
in ``WORLD EXPLORER/frontend/dist`` in a source checkout. It is served from a
private uvicorn thread on 127.0.0.1 together with the small Google Maps /
Geocoding / Street View proxy used by the page.

Offline-first: without Google API keys the bundled Natural Earth globe still
works; key-only actions return a clear 503 instead of fake data. API keys stay
in the local process and are never logged.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import threading
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app import paths

logger = logging.getLogger("maya.world_explorer")

START_TIMEOUT_S = 10.0
DEFAULT_HOST = "127.0.0.1"


def find_web_dist() -> Path | None:
    """Locate the built World Explorer frontend (bundled build first)."""
    candidates: list[Path] = []
    override = os.environ.get("MAYA_WORLD_EXPLORER_DIR", "").strip()
    if override:
        candidates.append(Path(override).expanduser())
    # Packaged data: _internal/app/world_explorer (same parent as app.services).
    candidates.append(Path(__file__).resolve().parents[1] / "world_explorer")
    # Source checkout and nearby project folders (also works from dist/).
    candidates.append(paths.PROJECT_ROOT / "WORLD EXPLORER" / "frontend" / "dist")
    for parent in [paths.APP_ROOT, *list(paths.APP_ROOT.parents)[:5]]:
        candidates.append(parent / "WORLD EXPLORER" / "frontend" / "dist")

    seen: set[Path] = set()
    for candidate in candidates:
        try:
            resolved = candidate.resolve()
        except OSError:
            resolved = candidate
        if resolved in seen:
            continue
        seen.add(resolved)
        if (resolved / "index.html").is_file():
            return resolved
    return None


def _dotenv_candidates() -> list[Path]:
    roots = [paths.PROJECT_ROOT, paths.APP_ROOT, paths.maya_ai_dir()]
    roots.extend(list(paths.APP_ROOT.parents)[:5])
    candidates: list[Path] = []
    seen: set[Path] = set()
    for root in roots:
        for candidate in (
            root / "WORLD EXPLORER" / "backend" / ".env",
            root / ".env",
        ):
            try:
                resolved = candidate.resolve()
            except OSError:
                resolved = candidate
            if resolved not in seen:
                seen.add(resolved)
                candidates.append(candidate)
    return candidates


def load_world_explorer_env() -> None:
    """Read local .env files without overriding variables already set."""
    for candidate in _dotenv_candidates():
        if not candidate.is_file():
            continue
        try:
            lines = candidate.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for raw in lines:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            if key.startswith("export "):
                key = key[len("export ") :].strip()
            if not key.startswith("GOOGLE_"):
                continue
            value = value.strip().strip('"').strip("'")
            if key not in os.environ:
                os.environ[key] = value


def _key(name: str, fallback: str = "GOOGLE_MAPS_API_KEY") -> str:
    return (os.environ.get(name) or os.environ.get(fallback) or "").strip()


def create_world_explorer_app(dist_dir: Path | str) -> FastAPI:
    """Build the FastAPI app: API routes first, static frontend at ``/``."""
    root = Path(dist_dir)
    if not (root / "index.html").is_file():
        raise FileNotFoundError(
            f"World Explorer frontend not built in {root} "
            "(run `npm run build` in WORLD EXPLORER/frontend)"
        )
    load_world_explorer_env()

    app = FastAPI(
        title="Maya AI World Explorer",
        description="Local World Explorer page: Cesium globe plus optional Google Maps proxy",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    def health_payload() -> dict[str, Any]:
        return {
            "status": "ok",
            "service": "world-explorer-backend",
            "maps_key": bool(_key("GOOGLE_MAPS_API_KEY")),
            "geocoding_key": bool(_key("GOOGLE_GEOCODING_API_KEY")),
            "streetview_key": bool(_key("GOOGLE_STREETVIEW_API_KEY")),
        }

    @app.get("/api/health")
    @app.get("/health")
    async def health() -> dict[str, Any]:
        return health_payload()

    @app.get("/api/maps/token")
    @app.get("/maps/token")
    async def maps_token() -> JSONResponse:
        key = _key("GOOGLE_MAPS_API_KEY")
        if not key:
            raise HTTPException(
                status_code=503,
                detail="GOOGLE_MAPS_API_KEY is not configured in .env",
            )
        return JSONResponse({"mapsApiKey": key})

    @app.post("/api/maps/session")
    @app.post("/maps/session")
    async def maps_session(map_type: str = "satellite") -> JSONResponse:
        key = _key("GOOGLE_MAPS_API_KEY")
        if not key:
            raise HTTPException(
                status_code=503,
                detail="GOOGLE_MAPS_API_KEY is not configured in .env",
            )
        body = json.dumps(
            {
                "mapType": "roadmap" if map_type == "3d" else map_type,
                "language": "en-US",
                "region": "US",
            }
        ).encode("utf-8")
        request = urllib.request.Request(
            f"https://tile.googleapis.com/v1/createSession?key={key}",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                data = json.loads(response.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001 - network error surfaced to UI
            raise HTTPException(
                status_code=502, detail=f"Map Tiles session failed: {exc}"
            ) from exc
        session = data.get("session")
        if not session:
            raise HTTPException(
                status_code=502, detail=f"No session in response: {data}"
            )
        return JSONResponse(
            {
                "session": session,
                "expiry": data.get("expiry"),
                "mapType": map_type,
            }
        )

    @app.get("/api/geocode")
    @app.get("/geocode")
    async def geocode(q: str) -> JSONResponse:
        key = _key("GOOGLE_GEOCODING_API_KEY")
        if not key:
            raise HTTPException(
                status_code=503,
                detail="GOOGLE_GEOCODING_API_KEY is not configured in .env",
            )
        url = (
            "https://maps.googleapis.com/maps/api/geocode/json?"
            + urllib.parse.urlencode({"address": q, "key": key})
        )
        try:
            with urllib.request.urlopen(url, timeout=10) as response:
                data = json.loads(response.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001 - network error surfaced to UI
            raise HTTPException(
                status_code=502, detail=f"Geocoding failed: {exc}"
            ) from exc
        return JSONResponse(data)

    @app.get("/api/streetview/check")
    @app.get("/streetview/check")
    async def streetview_check(lat: float, lng: float) -> JSONResponse:
        key = _key("GOOGLE_STREETVIEW_API_KEY")
        if not key:
            raise HTTPException(
                status_code=503,
                detail="GOOGLE_STREETVIEW_API_KEY is not configured in .env",
            )
        url = (
            "https://maps.googleapis.com/maps/api/streetview/metadata?"
            + urllib.parse.urlencode(
                {"location": f"{lat},{lng}", "key": key}
            )
        )
        try:
            with urllib.request.urlopen(url, timeout=10) as response:
                data = json.loads(response.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001 - network error surfaced to UI
            raise HTTPException(
                status_code=502, detail=f"Street View check failed: {exc}"
            ) from exc
        return JSONResponse(data)

    app.mount("/", StaticFiles(directory=str(root), html=True), name="world-explorer")
    return app


class WorldExplorerService:
    """Owns the loopback uvicorn thread (mirrors ``ServerService``)."""

    def __init__(
        self,
        dist_dir: Path | str | None = None,
        *,
        port: int = 0,
    ) -> None:
        self._dist_dir = Path(dist_dir) if dist_dir is not None else None
        self._requested_port = int(port)
        self._lock = threading.RLock()
        self._app: FastAPI | None = None
        self._server: Any = None
        self._thread: threading.Thread | None = None
        self._started = threading.Event()
        self._url = ""
        self.last_error: str | None = None
        self.bound_port: int | None = None

    @property
    def dist_dir(self) -> Path | None:
        return self._dist_dir if self._dist_dir is not None else find_web_dist()

    @property
    def url(self) -> str:
        return self._url

    @property
    def running(self) -> bool:
        return bool(
            self._thread
            and self._thread.is_alive()
            and self._server is not None
            and self._url
        )

    @property
    def app(self) -> FastAPI:
        with self._lock:
            if self._app is None:
                directory = self.dist_dir
                if directory is None or not (directory / "index.html").is_file():
                    raise FileNotFoundError(
                        "World Explorer frontend build not found "
                        "(run `npm run build` in WORLD EXPLORER/frontend)"
                    )
                self._app = create_world_explorer_app(directory)
            return self._app

    def start(self, timeout: float = START_TIMEOUT_S) -> str:
        with self._lock:
            if self.running:
                return self._url
            self.last_error = None
            self.bound_port = None
            self._url = ""
            self._started.clear()
            thread = threading.Thread(
                target=self._serve, name="maya-world-explorer", daemon=True
            )
            self._thread = thread
            thread.start()

        if not self._started.wait(timeout):
            raise RuntimeError("World Explorer server did not start in time")
        if self.last_error:
            raise RuntimeError(self.last_error)
        if not self._url:
            raise RuntimeError("World Explorer server did not report a URL")
        return self._url

    def stop(self, timeout: float = 5.0) -> None:
        with self._lock:
            server = self._server
            thread = self._thread
        if server is not None:
            server.should_exit = True
        if thread is not None and thread.is_alive():
            thread.join(timeout=timeout)
        with self._lock:
            self._server = None
            self._thread = None
            self._url = ""
            self.bound_port = None

    def _serve(self) -> None:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            import uvicorn

            app_obj = self.app
            config = uvicorn.Config(
                app_obj,
                host=DEFAULT_HOST,
                port=self._requested_port,
                log_config=None,
                access_log=False,
                lifespan="off",
            )
            server = uvicorn.Server(config)
            self._server = server

            async def _run() -> None:
                task = asyncio.create_task(server.serve())
                while not server.started and not task.done():
                    await asyncio.sleep(0.03)
                if server.started:
                    port = self._bound_port(server) or self._requested_port
                    self.bound_port = port
                    self._url = f"http://{DEFAULT_HOST}:{port}/"
                    logger.info("World Explorer server listening on %s", self._url)
                else:
                    if task.done() and not task.cancelled():
                        exc = task.exception()
                        if exc is not None:
                            self.last_error = f"{type(exc).__name__}: {exc}"
                    if not self.last_error:
                        self.last_error = "World Explorer server failed to start"
                self._started.set()
                try:
                    await task
                except asyncio.CancelledError:
                    pass

            loop.run_until_complete(_run())
        except Exception as exc:  # noqa: BLE001 - surfaced through last_error
            self.last_error = f"{type(exc).__name__}: {exc}"
            logger.error("World Explorer server failed: %s", self.last_error)
        finally:
            self._started.set()
            try:
                loop.run_until_complete(loop.shutdown_asyncgens())
            except Exception:  # noqa: BLE001 - shutdown must continue
                pass
            loop.close()
            self._server = None

    @staticmethod
    def _bound_port(server: Any) -> int | None:
        try:
            sockets = server.servers[0].sockets
            if sockets:
                return int(sockets[0].getsockname()[1])
        except (AttributeError, IndexError, OSError):
            pass
        return None


_SHARED_SERVICE: WorldExplorerService | None = None
_SHARED_LOCK = threading.Lock()


def peek_shared_world_explorer() -> WorldExplorerService | None:
    """Return the shared service if created, without constructing one."""
    with _SHARED_LOCK:
        return _SHARED_SERVICE


def shared_world_explorer() -> WorldExplorerService:
    """Lazily create the process-wide World Explorer service."""
    global _SHARED_SERVICE
    with _SHARED_LOCK:
        if _SHARED_SERVICE is None:
            _SHARED_SERVICE = WorldExplorerService()
        return _SHARED_SERVICE


def stop_shared_world_explorer(timeout: float = 5.0) -> None:
    """Stop the shared server if it was ever started (app shutdown)."""
    global _SHARED_SERVICE
    with _SHARED_LOCK:
        service = _SHARED_SERVICE
        _SHARED_SERVICE = None
    if service is not None:
        service.stop(timeout=timeout)
