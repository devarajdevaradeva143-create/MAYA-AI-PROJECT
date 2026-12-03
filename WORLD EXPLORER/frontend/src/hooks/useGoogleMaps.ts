import { useEffect, useState } from "react";

export interface GoogleMapsState {
  mapsKey: string | null;
  session: string | null;
  session3d: string | null;
  status: "loading" | "ready" | "error";
  error: string | null;
}

async function postSession(mapType: string): Promise<string> {
  const response = await fetch(`/api/maps/session?map_type=${mapType}`, {
    method: "POST",
  });
  if (!response.ok) {
    const detail = await response.json().catch(() => ({}));
    throw new Error(detail.detail ?? `HTTP ${response.status}`);
  }
  const data = await response.json();
  return data.session as string;
}

export function useGoogleMaps(): GoogleMapsState {
  const [state, setState] = useState<GoogleMapsState>({
    mapsKey: null,
    session: null,
    session3d: null,
    status: "loading",
    error: null,
  });

  useEffect(() => {
    let cancelled = false;

    (async () => {
      try {
        const tokenResponse = await fetch("/api/maps/token");
        if (!tokenResponse.ok) {
          const detail = await tokenResponse.json().catch(() => ({}));
          throw new Error(detail.detail ?? `HTTP ${tokenResponse.status}`);
        }
        const { mapsApiKey } = await tokenResponse.json();

        // Satellite session + 3D session. 3D may fail independently (billing).
        const session = await postSession("satellite");
        let session3d: string | null = null;
        try {
          session3d = await postSession("3d");
        } catch {
          session3d = null;
        }

        if (cancelled) return;
        setState({ mapsKey: mapsApiKey, session, session3d, status: "ready", error: null });
      } catch (err) {
        if (cancelled) return;
        setState({
          mapsKey: null,
          session: null,
          session3d: null,
          status: "error",
          error: (err as Error).message,
        });
      }
    })();

    return () => {
      cancelled = true;
    };
  }, []);

  return state;
}
