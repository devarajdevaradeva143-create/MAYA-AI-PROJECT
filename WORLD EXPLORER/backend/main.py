"""World Explorer backend - FastAPI server for Google Maps / 3D Tiles / Street View data.

Run:
    python -m uvicorn main:app --host 127.0.0.1 --port 8765

Environment (.env in this folder or project root):
    GOOGLE_MAPS_API_KEY=...      # Maps JavaScript API + Map Tiles API
    GOOGLE_GEOCODING_API_KEY=... # optional; falls back to MAPS key
    GOOGLE_STREETVIEW_API_KEY=... # optional; falls back to MAPS key
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

# Load .env from this folder first, then the project root.
_HERE = Path(__file__).resolve().parent
for candidate in (_HERE / ".env", _HERE.parent.parent / ".env"):
    if candidate.is_file():
        load_dotenv(candidate, override=False)

app = FastAPI(
    title="World Explorer Backend",
    description="MAYA AI World Explorer - Google satellite, 3D Tiles, Street View",
    version="0.1.0",
)

# CORS - allow the React frontend (Vite dev server or production build).
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:8765",
        "http://localhost:8765",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _key(name: str, fallback: str = "GOOGLE_MAPS_API_KEY") -> str:
    return (os.environ.get(name) or os.environ.get(fallback) or "").strip()


@app.get("/")
async def root() -> dict:
    return {"service": "world-explorer-backend", "version": "0.1.0"}


@app.get("/health")
async def health() -> dict:
    return {
        "status": "ok",
        "service": "world-explorer-backend",
        "maps_key": bool(_key("GOOGLE_MAPS_API_KEY")),
        "geocoding_key": bool(_key("GOOGLE_GEOCODING_API_KEY")),
        "streetview_key": bool(_key("GOOGLE_STREETVIEW_API_KEY")),
    }


@app.get("/maps/token")
async def maps_token() -> JSONResponse:
    """Return the Maps JavaScript API key for the frontend.

    The key is served only on loopback; it never leaves the local machine.
    """
    key = _key("GOOGLE_MAPS_API_KEY")
    if not key:
        raise HTTPException(
            status_code=503,
            detail="GOOGLE_MAPS_API_KEY is not configured in .env",
        )
    return JSONResponse({"mapsApiKey": key})


@app.post("/maps/session")
async def maps_session(map_type: str = "satellite") -> JSONResponse:
    """Create a Google Map Tiles API session token.

    ``map_type``: ``satellite`` (2D satellite), ``roadmap`` (2D map), or
    ``3d`` (Photorealistic 3D Tiles). The session token is short-lived and is
    used by the frontend tile URLs.
    """
    key = _key("GOOGLE_MAPS_API_KEY")
    if not key:
        raise HTTPException(
            status_code=503,
            detail="GOOGLE_MAPS_API_KEY is not configured in .env",
        )
    import json
    import urllib.request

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
    except Exception as exc:  # pragma: no cover - network
        raise HTTPException(status_code=502, detail=f"Map Tiles session failed: {exc}") from exc
    session = data.get("session")
    if not session:
        raise HTTPException(status_code=502, detail=f"No session in response: {data}")
    return JSONResponse({"session": session, "expiry": data.get("expiry"), "mapType": map_type})


@app.get("/geocode")
async def geocode(q: str) -> JSONResponse:
    """Forward a geocode request to Google Geocoding API."""
    key = _key("GOOGLE_GEOCODING_API_KEY")
    if not key:
        raise HTTPException(
            status_code=503,
            detail="GOOGLE_GEOCODING_API_KEY is not configured in .env",
        )
    import urllib.parse
    import urllib.request

    url = (
        "https://maps.googleapis.com/maps/api/geocode/json?"
        + urllib.parse.urlencode({"address": q, "key": key})
    )
    try:
        with urllib.request.urlopen(url, timeout=10) as response:
            import json

            data = json.loads(response.read().decode("utf-8"))
    except Exception as exc:  # pragma: no cover - network
        raise HTTPException(status_code=502, detail=f"Geocoding failed: {exc}") from exc
    return JSONResponse(data)


@app.get("/streetview/check")
async def streetview_check(lat: float, lng: float) -> JSONResponse:
    """Check Street View availability for a coordinate via the metadata API."""
    key = _key("GOOGLE_STREETVIEW_API_KEY")
    if not key:
        raise HTTPException(
            status_code=503,
            detail="GOOGLE_STREETVIEW_API_KEY is not configured in .env",
        )
    import json
    import urllib.parse
    import urllib.request

    url = (
        "https://maps.googleapis.com/maps/api/streetview/metadata?"
        + urllib.parse.urlencode({"location": f"{lat},{lng}", "key": key})
    )
    try:
        with urllib.request.urlopen(url, timeout=10) as response:
            data = json.loads(response.read().decode("utf-8"))
    except Exception as exc:  # pragma: no cover - network
        raise HTTPException(status_code=502, detail=f"Street View check failed: {exc}") from exc
    return JSONResponse(data)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8765)
