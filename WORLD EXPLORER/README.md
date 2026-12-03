# MAYA AI — World Explorer

Interactive 3D Earth explorer: Google satellite tiles, Photorealistic 3D Tiles,
Street View, and a JARVIS-style HUD. Built with CesiumJS + React + FastAPI.

## Architecture

```
WORLD EXPLORER/
├── backend/            FastAPI on 127.0.0.1:8765
│   ├── main.py         Google Maps session / geocode / Street View proxy
│   └── .env.example    API key template (copy to .env)
└── frontend/           Vite + React + TypeScript + CesiumJS
    └── src/
        ├── components/ GlobeViewer, SearchBox, ZoomRail, StreetViewOverlay
        └── hooks/      useGoogleMaps (token + tile sessions)
```

The browser never talks to Google directly except through tile URLs. The
backend creates short-lived Map Tiles API sessions and proxies geocoding.

## Quick start

1. **Backend**
   ```powershell
   cd "WORLD EXPLORER\backend"
   python -m venv .venv
   .\.venv\Scripts\pip install -r requirements.txt
   Copy-Item .env.example .env   # then fill GOOGLE_MAPS_API_KEY
   .\.venv\Scripts\python -m uvicorn main:app --host 127.0.0.1 --port 8765
   ```

2. **Frontend**
   ```powershell
   cd "WORLD EXPLORER\frontend"
   npm install
   npm run dev
   ```

3. Open http://127.0.0.1:5173

Or use the one-shot launcher: `.\run.ps1` from this folder.

## Google Cloud setup

Enable these APIs on the same project/key:

| API | Used for |
|---|---|
| Map Tiles API | 2D satellite tiles + Photorealistic 3D Tiles |
| Maps JavaScript API | Street View panorama |
| Geocoding API | Search box |

Put the key in `WORLD EXPLORER\backend\.env`:

```
GOOGLE_MAPS_API_KEY=your_key_here
```

Never commit `.env`. The key stays on the local backend.

## Behaviour without a key

The globe still works: Cesium's bundled Natural Earth II tiles load offline
(no fake satellite imagery). Search, 3D Tiles, and Street View show a clear
"needs API key" message until `.env` is configured.

## Zoom levels

Space → Globe → Continent → Country → State → City → Local → Street.
Street level hands off to the Street View panorama overlay.

## Controls

| Input | Action |
|---|---|
| Search box | Geocode and fly to a place |
| Zoom rail | Jump to one of the 8 zoom levels |
| Voice button | English commands: "go to Paris", "zoom in", "street view", "3d tiles", "city level" |
| Gestures button | Webcam hand gestures: victory = Street View, thumbs up = 3D, point = zoom in, fist = zoom out |
| 3D Tiles button | Toggle Photorealistic 3D Tiles (needs API key) |

## Status

- [x] Backend scaffold (health, token, tile session, geocode, Street View check)
- [x] CesiumJS globe with Google satellite + offline Natural Earth fallback
- [x] Photorealistic 3D Tiles toggle
- [x] Street View overlay
- [x] Search + zoom rail + HUD
- [x] Three.js effects layer (flight warp starfield)
- [x] Voice commands (English, Web Speech API)
- [x] MediaPipe gesture control (victory = Street View, thumbs up = 3D, point = zoom in, fist = zoom out)
- [ ] Desktop packaging

## Tests / checks

```powershell
cd "WORLD EXPLORER/frontend"
npm run build          # TypeScript + Vite production build

cd "..\backend"
python -m pytest test_main.py -q   # offline API paths (no Google calls)
```
