import { useEffect, useRef, useState } from "react";
import { Mic, Square, X, LoaderCircle } from "lucide-react";
import { api } from "./api";

type Props = {
  disabled: boolean;
  active: (value: boolean) => void;
  submit: (message: string) => void;
  error: (message: string) => void;
  approval: boolean;
};
export function Voice({ disabled, active, submit, error, approval }: Props) {
  const [phase, setPhase] = useState<
    "idle" | "starting" | "recording" | "sending"
  >("idle");
  const session = useRef<AbortController | null>(null);
  const recording = useRef<MediaRecorder | null>(null);
  function cancel() {
    session.current?.abort();
    session.current = null;
    recording.current = null;
    setPhase("idle");
    active(false);
  }
  useEffect(
    () => () => {
      session.current?.abort();
      active(false);
    },
    [active],
  );

  async function listen() {
    window.speechSynthesis?.cancel();
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      error(
        "Voice needs a microphone and a supported browser on HTTPS or localhost.",
      );
      return;
    }
    error("");
    const controller = new AbortController();
    session.current = controller;
    const { signal } = controller;
    active(true);
    setPhase("starting");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const release = () => stream.getTracks().forEach((track) => track.stop());
      if (signal.aborted) {
        release();
        return;
      }
      signal.addEventListener("abort", release);
      const mimeType = ["audio/webm", "audio/mp4", "audio/ogg"].find((type) =>
        MediaRecorder.isTypeSupported(type),
      );
      if (!mimeType)
        throw Error("This browser can’t record a supported audio format.");
      const recorder = new MediaRecorder(stream, { mimeType });
      recording.current = recorder;
      const chunks: Blob[] = [];
      recorder.ondataavailable = (e) => chunks.push(e.data);
      const clip = await new Promise<Blob>((resolve, reject) => {
        recorder.onerror = () => reject(Error("Recording failed. Try again."));
        recorder.onstop = () => {
          release();
          resolve(new Blob(chunks, { type: mimeType }));
        };
        recorder.start();
        setPhase("recording");
        const timer = setTimeout(() => {
          if (recorder.state === "recording") {
            reject(Error("Recording limit reached. Try a shorter prompt."));
            recorder.stop();
          }
        }, 30000);
        recorder.addEventListener("stop", () => clearTimeout(timer));
      });
      if (signal.aborted) return;
      setPhase("sending");
      const { text } = await api<{ text: string }>(
        "genie/transcribe",
        "POST",
        clip,
        signal,
      );
      if (signal.aborted) return;
      const message = text
        .trim()
        .replace(/[.!]+$/, "")
        .trim();
      cancel();
      if (!message) return error("Please try speaking again.");
      if (
        /^(yes|yes,? confirm (the )?order|confirm (my |the )?order)$/i.test(
          message,
        )
      ) {
        if (!approval)
          return error(
            "Review your cart first, then say “yes” in a new recording.",
          );
        submit("yes");
      } else submit(message);
    } catch (e) {
      if (signal.aborted) return;
      cancel();
      error(
        e instanceof DOMException
          ? "Couldn’t access your microphone. Check site permissions and try again."
          : (e as Error).message,
      );
    }
  }
  if (phase === "idle")
    return (
      <button
        type="button"
        className="mic"
        aria-label="Voice message"
        title="Record a voice message"
        disabled={disabled}
        onClick={listen}
      >
        <Mic />
      </button>
    );
  return (
    <div className="listening">
      <button type="button" aria-label="Cancel recording" onClick={cancel}>
        <X />
      </button>
      <span role="status">
        {phase === "starting"
          ? "Opening microphone…"
          : phase === "recording"
            ? "Listening…"
            : "Transcribing…"}
      </span>
      {phase === "recording" ? (
        <button
          type="button"
          className="primary"
          onClick={() => recording.current?.stop()}
        >
          <Square />
          Stop & send
        </button>
      ) : (
        <LoaderCircle className="spin" />
      )}
    </div>
  );
}
