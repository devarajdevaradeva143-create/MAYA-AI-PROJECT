import { forwardRef, useCallback, useEffect, useImperativeHandle, useRef } from "react";
import {
  Viewer,
  Cartesian3,
  Color,
  Ion,
  ImageryLayer,
  UrlTemplateImageryProvider,
  TileMapServiceImageryProvider,
  buildModuleUrl,
  Cesium3DTileset,
  Math as CesiumMath,
} from "cesium";

export interface GlobeViewerHandle {
  search: (query: string) => void;
  flyToLevel: (level: string) => void;
  zoom: (delta: number) => void;
  getCameraPosition: () => { lat: number; lng: number; height: number } | null;
  toggle3D: () => Promise<boolean>;
}

interface Props {
  mapsKey: string | null;
  session: string | null;
  session3d: string | null;
  onLevelChange: (level: string) => void;
  onToast: (msg: string) => void;
  onFlightChange?: (flying: boolean) => void;
}

const LEVELS: Record<string, number> = {
  space: 25_000_000,
  globe: 12_000_000,
  continent: 4_000_000,
  country: 1_200_000,
  state: 250_000,
  city: 12_000,
  local: 1_500,
  street: 50,
};

export const GlobeViewer = forwardRef<GlobeViewerHandle, Props>(
  ({ mapsKey, session, session3d, onLevelChange, onToast, onFlightChange }, ref) => {
    const containerRef = useRef<HTMLDivElement>(null);
    const viewerRef = useRef<Viewer | null>(null);
    const tilesetRef = useRef<Cesium3DTileset | null>(null);

    const flight = useCallback(
      (duration: number, action: () => void) => {
        onFlightChange?.(true);
        action();
        window.setTimeout(() => onFlightChange?.(false), duration * 1000 + 250);
      },
      [onFlightChange]
    );

    useEffect(() => {
      if (!containerRef.current || viewerRef.current) return;

      Ion.defaultAccessToken = "";

      const viewer = new Viewer(containerRef.current, {
        animation: false,
        timeline: false,
        baseLayerPicker: false,
        geocoder: false,
        homeButton: false,
        sceneModePicker: false,
        navigationHelpButton: false,
        fullscreenButton: false,
        infoBox: false,
        selectionIndicator: false,
        baseLayer: false,
        scene3DOnly: true,
        requestRenderMode: true,
        maximumRenderTimeChange: Infinity,
      });

      viewer.scene.backgroundColor = Color.fromCssColorString("#05070f");
      viewer.scene.globe.baseColor = Color.fromCssColorString("#0a1420");
      if (viewer.scene.skyAtmosphere) viewer.scene.skyAtmosphere.show = true;

      viewerRef.current = viewer;
      return () => {
        if (viewerRef.current === viewer) viewerRef.current = null;
        tilesetRef.current?.destroy();
        tilesetRef.current = null;
        if (!viewer.isDestroyed()) viewer.destroy();
      };
    }, []);

    // Imagery: Google satellite when live, bundled Natural Earth offline.
    useEffect(() => {
      const viewer = viewerRef.current;
      if (!viewer || viewer.isDestroyed()) return;

      let cancelled = false;
      viewer.imageryLayers.removeAll();

      if (mapsKey && session) {
        const google = new UrlTemplateImageryProvider({
          url: `https://tile.googleapis.com/v1/2dtiles/{z}/{x}/{y}?session=${session}&key=${mapsKey}`,
          maximumLevel: 22,
          credit: "Google",
        });
        viewer.imageryLayers.add(new ImageryLayer(google));
      } else {
        // Cesium ships Natural Earth II tiles inside the package - true offline.
        TileMapServiceImageryProvider.fromUrl(
          buildModuleUrl("Assets/Textures/NaturalEarthII")
        ).then((provider) => {
          if (!cancelled && viewerRef.current === viewer && !viewer.isDestroyed()) {
            viewer.imageryLayers.add(new ImageryLayer(provider));
          }
        });
      }

      return () => {
        cancelled = true;
      };
    }, [mapsKey, session]);

    // Zoom level reporting.
    useEffect(() => {
      const viewer = viewerRef.current;
      if (!viewer || viewer.isDestroyed()) return;
      const handler = () => {
        if (viewer.isDestroyed()) return;
        const height = viewer.camera.positionCartographic.height;
        let level = "globe";
        for (const [name, h] of Object.entries(LEVELS)) {
          if (height > h * 0.7) level = name;
        }
        onLevelChange(level);
      };
      viewer.camera.changed.addEventListener(handler);
      return () => {
        if (!viewer.isDestroyed()) {
          viewer.camera.changed.removeEventListener(handler);
        }
      };
    }, [onLevelChange]);

    useImperativeHandle(ref, () => ({
      search(query: string) {
        const viewer = viewerRef.current;
        if (!viewer) return;
        fetch(`/api/geocode?q=${encodeURIComponent(query)}`)
          .then((r) => r.json())
          .then((data) => {
            const loc = data?.results?.[0]?.geometry?.location;
            if (!loc) {
              onToast(`No result for "${query}".`);
              return;
            }
            flight(2.5, () =>
              viewer.camera.flyTo({
                destination: Cartesian3.fromDegrees(loc.lng, loc.lat, 12_000),
                duration: 2.5,
              })
            );
            onToast(`Flying to ${data.results[0].formatted_address}`);
          })
          .catch(() => onToast("Geocoding unavailable — backend not running?"));
      },
      flyToLevel(level: string) {
        const viewer = viewerRef.current;
        if (!viewer) return;
        const height = LEVELS[level];
        if (!height) return;
        const carto = viewer.camera.positionCartographic;
        const lat = CesiumMath.toDegrees(carto.latitude);
        const lng = CesiumMath.toDegrees(carto.longitude);
        flight(1.6, () =>
          viewer.camera.flyTo({
            destination: Cartesian3.fromDegrees(lng, lat, height),
            duration: 1.6,
          })
        );
      },
      zoom(delta: number) {
        const viewer = viewerRef.current;
        if (!viewer) return;
        const height = viewer.camera.positionCartographic.height;
        // Multiplicative steps feel natural at every scale.
        const target = Math.max(30, Math.min(30_000_000, height * (delta > 0 ? 1.6 : 0.6)));
        const carto = viewer.camera.positionCartographic;
        const lat = CesiumMath.toDegrees(carto.latitude);
        const lng = CesiumMath.toDegrees(carto.longitude);
        flight(0.9, () =>
          viewer.camera.flyTo({
            destination: Cartesian3.fromDegrees(lng, lat, target),
            duration: 0.9,
          })
        );
      },
      getCameraPosition() {
        const viewer = viewerRef.current;
        if (!viewer) return null;
        const carto = viewer.camera.positionCartographic;
        return {
          lat: CesiumMath.toDegrees(carto.latitude),
          lng: CesiumMath.toDegrees(carto.longitude),
          height: carto.height,
        };
      },
      async toggle3D() {
        const viewer = viewerRef.current;
        if (!viewer) return false;
        if (tilesetRef.current) {
          viewer.scene.primitives.remove(tilesetRef.current);
          tilesetRef.current = null;
          onToast("Photorealistic 3D Tiles off.");
          return false;
        }
        if (!mapsKey || !session3d) {
          onToast("3D Tiles need a Google Maps key with Map Tiles API enabled.");
          return false;
        }
        try {
          const tileset = await Cesium3DTileset.fromUrl(
            `https://tile.googleapis.com/v1/3dtiles/root.json?key=${mapsKey}&session=${session3d}`,
            { maximumScreenSpaceError: 16 }
          );
          viewer.scene.primitives.add(tileset);
          tilesetRef.current = tileset;
          onToast("Photorealistic 3D Tiles on.");
          return true;
        } catch {
          onToast("3D Tiles unavailable for this view / API not enabled.");
          return false;
        }
      },
    }));

    return <div id="cesiumContainer" ref={containerRef} />;
  }
);
