import { useEffect, useRef, useState, useCallback } from "react";
import { GlobeViewer, type GlobeViewerHandle } from "./components/GlobeViewer";
import { EffectsLayer } from "./components/EffectsLayer";
import { SearchBox } from "./components/SearchBox";
import { ZoomRail } from "./components/ZoomRail";
import { StreetViewOverlay } from "./components/StreetViewOverlay";
import { StatusPill } from "./components/StatusPill";
import { useGoogleMaps } from "./hooks/useGoogleMaps";
import { useVoiceCommands } from "./hooks/useVoiceCommands";
import { useGestures } from "./hooks/useGestures";
import { GestureCamera } from "./components/GestureCamera";

interface SvPosition {
  lat: number;
  lng: number;
  height: number;
}

export default function App() {
  const globeRef = useRef<GlobeViewerHandle>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [streetViewActive, setStreetViewActive] = useState(false);
  const [svPosition, setSvPosition] = useState<SvPosition | null>(null);
  const [currentLevel, setCurrentLevel] = useState("globe");
  const [tiles3d, setTiles3d] = useState(false);
  const [flying, setFlying] = useState(false);
  const { mapsKey, session, session3d, status, error } = useGoogleMaps();

  const showToast = useCallback((msg: string) => {
    setToast(msg);
    window.setTimeout(() => setToast(null), 4500);
  }, []);

  useEffect(() => {
    if (error) showToast(`Google Maps: ${error}`);
  }, [error, showToast]);

  const handleSearch = useCallback((query: string) => {
    globeRef.current?.search(query);
  }, []);

  const handleLevel = useCallback((level: string) => {
    setCurrentLevel(level);
    globeRef.current?.flyToLevel(level);
  }, []);

  const handleStreetView = useCallback(() => {
    const pos = globeRef.current?.getCameraPosition();
    if (!pos) {
      showToast("Point the camera at a location first.");
      return;
    }
    setSvPosition(pos);
    setStreetViewActive(true);
  }, [showToast]);

  const handle3D = useCallback(async () => {
    const on = await globeRef.current?.toggle3D();
    setTiles3d(!!on);
  }, []);

  const handleZoom = useCallback((delta: number) => {
    globeRef.current?.zoom(delta);
  }, []);

  const voice = useVoiceCommands({
    onSearch: handleSearch,
    onLevel: handleLevel,
    onZoom: handleZoom,
    onStreetView: handleStreetView,
    onToggle3D: () => {
      void handle3D();
    },
    onToast: showToast,
  });

  const gestures = useGestures({
    onZoom: handleZoom,
    onStreetView: handleStreetView,
    onToggle3D: () => {
      void handle3D();
    },
    onToast: showToast,
  });

  return (
    <div style={{ position: "relative", width: "100%", height: "100%" }}>
      <GlobeViewer
        ref={globeRef}
        mapsKey={mapsKey}
        session={session}
        session3d={session3d}
        onLevelChange={setCurrentLevel}
        onToast={showToast}
        onFlightChange={setFlying}
      />

      <EffectsLayer intensity={flying ? 1 : 0} />

      <div className="hud hud-top">
        <div className="panel brand">
          <h1>MAYA AI</h1>
          <p>WORLD EXPLORER</p>
        </div>
        <SearchBox onSearch={handleSearch} />
      </div>

      <div className="hud hud-bottom">
        <ZoomRail active={currentLevel} onSelect={handleLevel} />
        <div
          style={{
            display: "flex",
            flexDirection: "column",
            gap: 8,
            alignItems: "flex-end",
          }}
        >
          <StatusPill
            online={!!mapsKey && !!session}
            label={mapsKey && session ? "GOOGLE LIVE" : "OFFLINE GLOBE"}
          />
          <button
            className={`ctrl-btn${voice.listening ? " active" : ""}`}
            onClick={voice.listening ? voice.stop : voice.start}
            title={voice.supported ? "Voice commands" : "Voice needs Chrome or Edge"}
          >
            {voice.listening ? "MIC ON — STOP" : "VOICE"}
          </button>
          <button
            className={`ctrl-btn${gestures.active ? " active" : ""}`}
            onClick={() => {
              if (gestures.active) {
                gestures.stop();
              } else {
                void gestures.start();
              }
            }}
          >
            {gestures.starting ? "CAM…" : gestures.active ? "GESTURES ON" : "GESTURES"}
          </button>
          <button className="ctrl-btn" onClick={() => void handle3D()}>
            {tiles3d ? "3D TILES OFF" : "3D TILES ON"}
          </button>
          <button className="ctrl-btn" onClick={handleStreetView}>
            STREET VIEW
          </button>
        </div>
      </div>

      <GestureCamera
        active={gestures.active}
        gesture={gestures.currentGesture}
        videoRef={gestures.videoRef}
      />

      <StreetViewOverlay
        active={streetViewActive}
        mapsKey={mapsKey}
        position={svPosition}
        onClose={() => setStreetViewActive(false)}
      />

      {toast && <div className="panel toast">{toast}</div>}

      {status === "loading" && (
        <div className="panel toast">Connecting to Google Maps…</div>
      )}
    </div>
  );
}
