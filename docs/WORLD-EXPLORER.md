# World Explorer

Interactive 3D Earth module: Google satellite tiles, Photorealistic 3D Tiles,
Street View, English voice commands, MediaPipe hand gestures, and a JARVIS HUD.

Full guide: [`../WORLD EXPLORER/README.md`](../WORLD%20EXPLORER/README.md)

## Layout

```
WORLD EXPLORER/
├── backend/     FastAPI on 127.0.0.1:8765 (tile sessions, geocode, Street View check)
└── frontend/    Vite + React + TS + CesiumJS + Three.js + MediaPipe
```

## Run

```powershell
cd "WORLD EXPLORER"
.\run.ps1
```

- Frontend: http://127.0.0.1:5173
- Backend: http://127.0.0.1:8765/docs

## Google Cloud

Enable Map Tiles API, Maps JavaScript API, and Geocoding API, then put the key in
`WORLD EXPLORER/backend/.env`:

```
GOOGLE_MAPS_API_KEY=...
```

Without a key the globe still works using Cesium's bundled Natural Earth II
tiles (no fake satellite imagery). Search, 3D Tiles, and Street View show a
clear "needs API key" message.

## Features

| Feature | Notes |
|---|---|
| CesiumJS globe | Space → globe → continent → country → state → city → local → street |
| Google satellite | Map Tiles API session, 2D tiles |
| Photorealistic 3D Tiles | Map Tiles API 3D session, toggle in HUD |
| Street View | Maps JavaScript API panorama, graceful no-coverage message |
| Search | Geocoding API through the backend proxy |
| Voice | Web Speech API: "go to Paris", "zoom in", "street view", "3d tiles" |
| Gestures | MediaPipe: victory = Street View, thumbs up = 3D, point = zoom in, fist = zoom out |
| Effects | Three.js starfield warp during flights |

## Tests / checks

```powershell
cd "WORLD EXPLORER/frontend"
npm run build          # TypeScript + Vite production build
```
