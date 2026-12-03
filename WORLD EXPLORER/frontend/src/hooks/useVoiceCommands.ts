import { useCallback, useEffect, useRef, useState } from "react";

export interface VoiceCommandHandlers {
  onSearch: (query: string) => void;
  onLevel: (level: string) => void;
  onZoom: (delta: number) => void;
  onStreetView: () => void;
  onToggle3D: () => void;
  onToast: (message: string) => void;
}

interface SpeechRecognitionEventLike {
  results: ArrayLike<{
    isFinal: boolean;
    0: { transcript: string };
  }>;
  resultIndex: number;
}

interface SpeechRecognitionLike {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  start: () => void;
  stop: () => void;
  abort: () => void;
  onresult: ((event: SpeechRecognitionEventLike) => void) | null;
  onend: (() => void) | null;
  onerror: ((event: { error: string }) => void) | null;
}

type RecognitionCtor = new () => SpeechRecognitionLike;

const LEVEL_WORDS: Record<string, string> = {
  space: "space",
  globe: "globe",
  planet: "globe",
  continent: "continent",
  country: "country",
  state: "state",
  city: "city",
  local: "local",
  street: "street",
};

export function useVoiceCommands(handlers: VoiceCommandHandlers) {
  const [listening, setListening] = useState(false);
  const [supported, setSupported] = useState(false);
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);
  const handlersRef = useRef(handlers);
  handlersRef.current = handlers;

  useEffect(() => {
    const w = window as unknown as {
      SpeechRecognition?: RecognitionCtor;
      webkitSpeechRecognition?: RecognitionCtor;
    };
    const Ctor = w.SpeechRecognition ?? w.webkitSpeechRecognition;
    if (!Ctor) return;
    setSupported(true);

    const recognition = new Ctor();
    recognition.continuous = true;
    recognition.interimResults = false;
    recognition.lang = "en-US";

    recognition.onresult = (event) => {
      for (let i = event.resultIndex; i < event.results.length; i += 1) {
        const result = event.results[i];
        if (!result.isFinal) continue;
        const transcript = result[0].transcript.trim().toLowerCase();
        if (!transcript) continue;
        if (/^(stop listening|stop|quiet|shut up)$/.test(transcript)) {
          handlersRef.current.onToast("Voice commands stopped.");
          recognition.stop();
          return;
        }
        dispatch(transcript, handlersRef.current);
      }
    };
    recognition.onend = () => setListening(false);
    recognition.onerror = (event) => {
      if (event.error !== "aborted") {
        handlersRef.current.onToast(`Voice: ${event.error}`);
      }
      setListening(false);
    };

    recognitionRef.current = recognition;
    return () => {
      recognition.onresult = null;
      recognition.onend = null;
      recognition.onerror = null;
      recognition.abort();
      recognitionRef.current = null;
    };
  }, []);

  const start = useCallback(() => {
    const recognition = recognitionRef.current;
    if (!recognition) {
      handlersRef.current.onToast("Voice commands need Chrome or Edge.");
      return;
    }
    try {
      recognition.start();
      setListening(true);
      handlersRef.current.onToast("Listening… try “go to Paris” or “street view”.");
    } catch {
      // Already started.
    }
  }, []);

  const stop = useCallback(() => {
    recognitionRef.current?.stop();
    setListening(false);
  }, []);

  return { listening, supported, start, stop };
}

function dispatch(transcript: string, handlers: VoiceCommandHandlers): void {
  // "go to X" / "fly to X" / "search X" / "show me X"
  const search = transcript.match(
    /^(?:go to|fly to|search(?: for)?|show me|take me to|navigate to)\s+(.+)$/
  );
  if (search) {
    handlers.onSearch(search[1].replace(/[.?!]$/, ""));
    return;
  }

  if (/^(zoom in|closer|move closer)$/.test(transcript)) {
    handlers.onZoom(-1);
    return;
  }
  if (/^(zoom out|farther|move back|wider)$/.test(transcript)) {
    handlers.onZoom(1);
    return;
  }

  if (/(street view|street level|ground level)/.test(transcript)) {
    handlers.onStreetView();
    return;
  }

  if (/(3d tiles|photorealistic|3d buildings|toggle 3d)/.test(transcript)) {
    handlers.onToggle3D();
    return;
  }

  const levelMatch = transcript.match(
    /^(?:go to|show|switch to)?\s*(space|globe|planet|continent|country|state|city|local|street)(?:\s+(?:view|level))?$/
  );
  if (levelMatch) {
    handlers.onLevel(LEVEL_WORDS[levelMatch[1]] ?? levelMatch[1]);
    return;
  }

  handlers.onToast(`Didn't understand: “${transcript}”`);
}
