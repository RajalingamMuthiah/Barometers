import { Lock, Mic, Square } from "lucide-react";
import { useEffect, useRef, useState } from "react";

type MicMode = "idle" | "holding" | "locked";

interface MicButtonProps {
  disabled?: boolean;
  onShortCapture: (blob: Blob) => Promise<void>;
  onChunkCapture: (blob: Blob) => Promise<void>;
  onNotice: (message: string | null) => void;
}

interface RecorderSelection {
  mimeType: string;
  extension: "webm" | "ogg" | "mp4";
}

const LOCK_THRESHOLD = 80;
const CHUNK_INTERVAL_MS = 4000;
const STOP_FLUSH_DELAY_MS = 120;

const PREFERRED_RECORDING_TYPES: RecorderSelection[] = [
  { mimeType: "audio/webm;codecs=opus", extension: "webm" },
  { mimeType: "audio/webm", extension: "webm" },
  { mimeType: "audio/ogg;codecs=opus", extension: "ogg" },
  { mimeType: "audio/ogg", extension: "ogg" },
  { mimeType: "audio/mp4", extension: "mp4" },
];

export function MicButton({ disabled = false, onShortCapture, onChunkCapture, onNotice }: MicButtonProps) {
  const [mode, setMode] = useState<MicMode>("idle");
  const [dragDistance, setDragDistance] = useState(0);

  const modeRef = useRef<MicMode>("idle");
  const startYRef = useRef(0);
  const pointerIdRef = useRef<number | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const holdChunksRef = useRef<Blob[]>([]);
  const intervalRef = useRef<number | null>(null);
  const activeMimeTypeRef = useRef<string>("audio/webm");
  const activeExtensionRef = useRef<"webm" | "ogg" | "mp4">("webm");
  const stopReasonRef = useRef<"short" | "locked" | null>(null);
  const startInFlightRef = useRef(false);
  const pendingShortStopRef = useRef(false);
  const observedDataRef = useRef(false);
  const stopFlushTimerRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      clearChunkTimer();
      streamRef.current?.getTracks().forEach((track) => track.stop());
    };
  }, []);

  function clearChunkTimer() {
    if (intervalRef.current !== null) {
      window.clearInterval(intervalRef.current);
      intervalRef.current = null;
    }
  }

  function clearStopFlushTimer() {
    if (stopFlushTimerRef.current !== null) {
      window.clearTimeout(stopFlushTimerRef.current);
      stopFlushTimerRef.current = null;
    }
  }

  function getRecorderSelection(): RecorderSelection {
    for (const candidate of PREFERRED_RECORDING_TYPES) {
      if (MediaRecorder.isTypeSupported(candidate.mimeType)) {
        return candidate;
      }
    }

    return { mimeType: "audio/webm", extension: "webm" };
  }

  async function ensureStream() {
    const supportsAudio = navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.MediaRecorder;
    if (!supportsAudio) {
      throw new Error("This browser cannot record audio. Use Manual Add instead.");
    }

    if (streamRef.current) {
      return streamRef.current;
    }

    streamRef.current = await navigator.mediaDevices.getUserMedia({ audio: true });
    return streamRef.current;
  }

  async function handleRecordedChunk(blob: Blob) {
    if (!blob.size) {
      return;
    }

    const normalizedChunk = new Blob([blob], {
      type: activeMimeTypeRef.current || blob.type || "audio/webm",
    });

    if (modeRef.current === "holding") {
      holdChunksRef.current.push(normalizedChunk);
      return;
    }

    if (modeRef.current === "locked") {
      await onChunkCapture(normalizedChunk);
    }
  }

  async function startRecording() {
    startInFlightRef.current = true;
    const stream = await ensureStream();
    const selection = getRecorderSelection();
    const recorderOptions = MediaRecorder.isTypeSupported(selection.mimeType) ? { mimeType: selection.mimeType } : undefined;
    const recorder = recorderOptions ? new MediaRecorder(stream, recorderOptions) : new MediaRecorder(stream);
    activeMimeTypeRef.current = recorder.mimeType || selection.mimeType;
    activeExtensionRef.current = selection.extension;
    holdChunksRef.current = [];
    stopReasonRef.current = null;
    observedDataRef.current = false;
    clearStopFlushTimer();

    recorder.ondataavailable = (event) => {
      if (event.data && event.data.size > 0) {
        observedDataRef.current = true;
      }
      void handleRecordedChunk(event.data);
    };
    recorder.onstop = async () => {
      clearChunkTimer();
      clearStopFlushTimer();
      const shouldSubmitShortCapture = stopReasonRef.current === "short";
      const shortCapture = new Blob(holdChunksRef.current, {
        type: activeMimeTypeRef.current || recorder.mimeType || "audio/webm",
      });
      holdChunksRef.current = [];
      modeRef.current = "idle";
      setMode("idle");
      setDragDistance(0);

      if (shouldSubmitShortCapture && shortCapture.size) {
        await onShortCapture(shortCapture);
      } else if (shouldSubmitShortCapture && !shortCapture.size) {
        onNotice("No audio captured. Hold the mic button a little longer and try again.");
      }
    };

    recorderRef.current = recorder;
    recorder.start(CHUNK_INTERVAL_MS);
    modeRef.current = "holding";
    setMode("holding");
    onNotice(null);
    startInFlightRef.current = false;

    // If the user released before getUserMedia/MediaRecorder finished starting,
    // preserve short-press semantics by stopping immediately after startup.
    if (pendingShortStopRef.current) {
      pendingShortStopRef.current = false;
      await stopShortRecording();
    }
  }

  function lockRecording() {
    if (modeRef.current !== "holding") {
      return;
    }

    modeRef.current = "locked";
    setMode("locked");
    setDragDistance(LOCK_THRESHOLD);
    clearChunkTimer();
    intervalRef.current = window.setInterval(() => {
      recorderRef.current?.requestData();
    }, CHUNK_INTERVAL_MS);
  }

  async function stopShortRecording() {
    const recorder = recorderRef.current;
    if (!recorder || recorder.state !== "recording") {
      return;
    }

    stopReasonRef.current = "short";
    // Request buffered data first to reduce zero-byte payloads on short holds.
    if (!observedDataRef.current) {
      recorder.requestData();
      clearStopFlushTimer();
      stopFlushTimerRef.current = window.setTimeout(() => {
        if (recorder.state !== "inactive") {
          recorder.stop();
        }
      }, STOP_FLUSH_DELAY_MS);
      return;
    }

    recorder.stop();
  }

  async function stopLockedRecording() {
    const recorder = recorderRef.current;
    if (!recorder || recorder.state !== "recording") {
      return;
    }

    stopReasonRef.current = "locked";
    clearChunkTimer();
    recorder.requestData();
    recorder.stop();
  }

  async function handlePointerDown(event: React.PointerEvent<HTMLButtonElement>) {
    event.preventDefault();
    if (disabled || modeRef.current !== "idle") {
      return;
    }

    pointerIdRef.current = event.pointerId;
    startYRef.current = event.clientY;
    event.currentTarget.setPointerCapture(event.pointerId);

    try {
      await startRecording();
    } catch (error) {
      startInFlightRef.current = false;
      pendingShortStopRef.current = false;
      onNotice(error instanceof Error ? error.message : "Audio permissions are unavailable.");
    }
  }

  function handlePointerMove(event: React.PointerEvent<HTMLButtonElement>) {
    if (pointerIdRef.current !== event.pointerId || modeRef.current !== "holding") {
      return;
    }

    const distance = Math.max(0, startYRef.current - event.clientY);
    setDragDistance(Math.min(distance, LOCK_THRESHOLD));
    if (distance >= LOCK_THRESHOLD) {
      lockRecording();
    }
  }

  function finishPointer(event: React.PointerEvent<HTMLButtonElement>) {
    if (pointerIdRef.current !== event.pointerId) {
      return;
    }

    pointerIdRef.current = null;
    event.currentTarget.releasePointerCapture(event.pointerId);

    if (startInFlightRef.current && modeRef.current === "idle") {
      pendingShortStopRef.current = true;
      setDragDistance(0);
      return;
    }

    if (modeRef.current === "holding") {
      void stopShortRecording();
      return;
    }

    setDragDistance(0);
  }

  const translateY = mode === "holding" ? -Math.min(dragDistance / 4, 18) : mode === "locked" ? -20 : 0;

  return (
    <div className={`mic-shell mic-shell--${mode}`}>
      <div className="mic-track" aria-hidden={mode === "idle"} />
      <div className="mic-hint">Slide up to lock</div>
      <button
        className={`mic-button mic-button--${mode}`}
        disabled={disabled}
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={finishPointer}
        onPointerCancel={finishPointer}
        style={{ transform: `translateY(${translateY}px)` }}
        type="button"
        aria-label={mode === "locked" ? "Recording locked" : "Hold to record"}
      >
        <span className="mic-ring" />
        {mode === "locked" ? <Lock size={28} /> : <Mic size={28} />}
      </button>
      {mode === "locked" ? (
        <button className="mic-stop" type="button" onClick={() => void stopLockedRecording()}>
          <Square size={16} />
          <span>Stop & send</span>
        </button>
      ) : null}
    </div>
  );
}