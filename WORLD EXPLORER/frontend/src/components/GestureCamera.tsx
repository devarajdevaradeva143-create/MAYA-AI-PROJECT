import { useEffect, type RefObject } from "react";

interface Props {
  active: boolean;
  gesture: string;
  videoRef: RefObject<HTMLVideoElement | null>;
}

export function GestureCamera({ active, gesture, videoRef }: Props) {
  useEffect(() => {
    // The hook owns a detached video element; mirror it into the preview.
    const preview = document.getElementById("gesture-preview") as HTMLVideoElement | null;
    const source = videoRef.current;
    if (preview && source) {
      preview.srcObject = source.srcObject;
      void preview.play().catch(() => undefined);
    }
  }, [active, videoRef]);

  if (!active) return null;

  return (
    <div
      className="panel"
      style={{
        position: "absolute",
        top: 90,
        right: 16,
        zIndex: 15,
        width: 180,
        padding: 8,
      }}
    >
      <video
        id="gesture-preview"
        muted
        playsInline
        style={{
          width: "100%",
          borderRadius: 8,
          transform: "scaleX(-1)",
          display: "block",
          background: "#000",
        }}
      />
      <div
        style={{
          marginTop: 6,
          fontSize: 10,
          letterSpacing: 1,
          color: "var(--text-dim)",
          textAlign: "center",
        }}
      >
        {gesture || "SHOW A GESTURE"}
      </div>
    </div>
  );
}
