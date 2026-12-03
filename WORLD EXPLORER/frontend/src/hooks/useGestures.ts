import { useCallback, useEffect, useRef, useState } from "react";

export interface GestureHandlers {
  onZoom: (delta: number) => void;
  onStreetView: () => void;
  onToggle3D: () => void;
  onToast: (message: string) => void;
}

interface GestureRecognizerLike {
  recognizeForVideo: (
    video: HTMLVideoElement,
    timestamp: number
  ) => {
    gestures: Array<Array<{ categoryName: string; score: number }>>;
  };
  close: () => void;
}

const GESTURE_COOLDOWN_MS = 1600;

const GESTURE_ACTIONS: Record<
  string,
  (handlers: GestureHandlers) => void
> = {
  Victory: (h) => h.onStreetView(),
  Thumb_Up: (h) => h.onToggle3D(),
  Pointing_Up: (h) => h.onZoom(-1),
  Closed_Fist: (h) => h.onZoom(1),
};

export function useGestures(handlers: GestureHandlers) {
  const [active, setActive] = useState(false);
  const [currentGesture, setCurrentGesture] = useState("");
  const [starting, setStarting] = useState(false);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const recognizerRef = useRef<GestureRecognizerLike | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const frameRef = useRef(0);
  const lastActionRef = useRef(0);
  const handlersRef = useRef(handlers);
  handlersRef.current = handlers;

  const stop = useCallback(() => {
    cancelAnimationFrame(frameRef.current);
    recognizerRef.current?.close();
    recognizerRef.current = null;
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    if (videoRef.current) videoRef.current.srcObject = null;
    setActive(false);
    setCurrentGesture("");
  }, []);

  const start = useCallback(async () => {
    if (starting || active) return;
    setStarting(true);
    try {
      const [{ FilesetResolver, GestureRecognizer }, stream] = await Promise.all([
        import("@mediapipe/tasks-vision"),
        navigator.mediaDevices.getUserMedia({
          video: { width: 640, height: 480, facingMode: "user" },
          audio: false,
        }),
      ]);

      const vision = await FilesetResolver.forVisionTasks(
        "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.18/wasm"
      );
      const recognizer = await GestureRecognizer.createFromOptions(vision, {
        baseOptions: {
          modelAssetPath:
            "https://storage.googleapis.com/mediapipe-models/gesture_recognizer/gesture_recognizer/float16/1/gesture_recognizer.task",
          delegate: "GPU",
        },
        runningMode: "VIDEO",
        numHands: 1,
      });

      const video = document.createElement("video");
      video.playsInline = true;
      video.muted = true;
      video.srcObject = stream;
      await video.play();
      videoRef.current = video;
      streamRef.current = stream;
      recognizerRef.current = recognizer as unknown as GestureRecognizerLike;
      setActive(true);
      handlersRef.current.onToast(
        "Gestures on: victory = Street View, thumbs up = 3D, point = zoom in, fist = zoom out."
      );

      let lastVideoTime = -1;
      const loop = () => {
        const vid = videoRef.current;
        const rec = recognizerRef.current;
        if (!vid || !rec) return;
        if (vid.currentTime !== lastVideoTime) {
          lastVideoTime = vid.currentTime;
          try {
            const result = rec.recognizeForVideo(vid, performance.now());
            const top = result.gestures?.[0]?.[0];
            if (top && top.score > 0.6) {
              setCurrentGesture(top.categoryName);
              const now = performance.now();
              if (now - lastActionRef.current > GESTURE_COOLDOWN_MS) {
                const action = GESTURE_ACTIONS[top.categoryName];
                if (action) {
                  lastActionRef.current = now;
                  action(handlersRef.current);
                }
              }
            } else {
              setCurrentGesture("");
            }
          } catch {
            // Frame not ready; keep looping.
          }
        }
        frameRef.current = requestAnimationFrame(loop);
      };
      frameRef.current = requestAnimationFrame(loop);
    } catch (err) {
      handlersRef.current.onToast(`Gestures unavailable: ${(err as Error).message}`);
      stop();
    } finally {
      setStarting(false);
    }
  }, [active, starting, stop]);

  useEffect(() => stop, [stop]);

  return { active, starting, currentGesture, start, stop, videoRef };
}
