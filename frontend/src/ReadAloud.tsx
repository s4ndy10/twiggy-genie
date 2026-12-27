import { useEffect, useState } from "react";
import { Volume2, Square } from "lucide-react";

export function ReadAloud({
  text, language, disabled,
}: { text: string; language?: "en" | "hi"; disabled: boolean }) {
  const [speaking, setSpeaking] = useState(false);
  const supported = typeof window !== "undefined" && "speechSynthesis" in window;
  useEffect(() => () => {
    if (supported) window.speechSynthesis.cancel();
  }, [supported]);
  if (!supported || !text) return null;
  function read() {
    const synth = window.speechSynthesis;
    synth.cancel();
    if (speaking) return setSpeaking(false);
    const speech = new SpeechSynthesisUtterance(text.slice(0, 2500));
    speech.lang = language === "hi" || /[\u0900-\u097f]/.test(text) ? "hi-IN" : "en-IN";
    const voices = synth.getVoices();
    const voice = voices.find((v) => v.lang === speech.lang)
      || voices.find((v) => v.lang.startsWith(speech.lang.slice(0, 2)));
    if (voice) speech.voice = voice;
    speech.onstart = () => setSpeaking(true);
    speech.onend = speech.onerror = () => setSpeaking(false);
    synth.speak(speech);
  }
  return (
    <button className="link read-aloud" disabled={disabled} onClick={read}>
      {speaking ? <Square /> : <Volume2 />}
      {speaking ? "Stop reading" : "Listen"}
    </button>
  );
}
