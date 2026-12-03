import { useEffect, useRef, useState } from "react";

interface Props {
  active: boolean;
  mapsKey: string | null;
  position: { lat: number; lng: number; height: number } | null;
  onClose: () => void;
}

type Status = "loading" | "ready" | "none" | "error";

declare global {
  interface Window {
    google?: {
      maps: {
        StreetViewService: new () => {
          getPanorama: (
            request: {
              location: { lat: number; lng: number };
              radius: number;
              source?: unknown;
            },
            callback: (
              data: { location?: { latLng?: unknown } } | null,
              status: string
            ) => void
          ) => void;
        };
        StreetViewSource: { OUTDOOR: unknown };
        StreetViewPanorama: new (
          container: HTMLElement,
          options: Record<string, unknown>
        ) => unknown;
      };
    };
    __mayaMapsPromise?: Promise<void>;
  }
}

function loadMapsApi(key: string): Promise<void> {
  if (window.google?.maps?.StreetViewPanorama) return Promise.resolve();
  if (window.__mayaMapsPromise) return window.__mayaMapsPromise;
  window.__mayaMapsPromise = new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = `https://maps.googleapis.com/maps/api/js?key=${encodeURIComponent(key)}&v=weekly`;
    script.async = true;
    script.onload = () => resolve();
    script.onerror = () => reject(new Error("Maps JavaScript API failed to load"));
    document.head.appendChild(script);
  });
  return window.__mayaMapsPromise;
}

export function StreetViewOverlay({ active, mapsKey, position, onClose }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [status, setStatus] = useState<Status>("loading");
  const [message, setMessage] = useState("");

  useEffect(() => {
    if (!active) return;
    if (!mapsKey) {
      setStatus("error");
      setMessage("Street View needs a Google Maps API key in .env.");
      return;
    }
    if (!position) {
      setStatus("error");
      setMessage("Point the camera at a location first.");
      return;
    }

    let cancelled = false;
    setStatus("loading");
    setMessage("");

    loadMapsApi(mapsKey)
      .then(() => {
        if (cancelled || !containerRef.current) return;
        const google = window.google!;
        const service = new google.maps.StreetViewService();
        service.getPanorama(
          {
            location: { lat: position.lat, lng: position.lng },
            radius: 1000,
            source: google.maps.StreetViewSource.OUTDOOR,
          },
          (data, result) => {
            if (cancelled || !containerRef.current) return;
            if (result === "OK" && data?.location?.latLng) {
              new google.maps.StreetViewPanorama(containerRef.current, {
                position: data.location.latLng,
                pov: { heading: 0, pitch: 0 },
                zoom: 1,
                addressControl: true,
                fullscreenControl: true,
                motionTracking: false,
                motionTrackingControl: false,
              });
              setStatus("ready");
            } else {
              setStatus("none");
              setMessage("No Street View coverage at this location.");
            }
          }
        );
      })
      .catch((err: Error) => {
        if (!cancelled) {
          setStatus("error");
          setMessage(err.message);
        }
      });

    return () => {
      cancelled = true;
      if (containerRef.current) containerRef.current.innerHTML = "";
    };
  }, [active, mapsKey, position]);

  if (!active) return null;

  return (
    <div className="streetview-overlay active">
      <div ref={containerRef} style={{ width: "100%", height: "100%" }} />

      {status !== "ready" && (
        <div
          className="panel toast"
          style={{ zIndex: 30, top: "50%", bottom: "auto", transform: "translate(-50%, -50%)" }}
        >
          {status === "loading" ? "Opening Street View…" : message}
        </div>
      )}

      <button className="ctrl-btn sv-close" onClick={onClose}>
        CLOSE
      </button>
    </div>
  );
}
