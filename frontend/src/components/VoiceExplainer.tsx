import { useState } from "react";
import { Volume2 } from "lucide-react";
import { fetchVoiceExplanation } from "@/services/api";
import type { VoiceResponse } from "@/services/types";

const LANGUAGES = [
  { code: "en", label: "English" },
  { code: "hinglish", label: "Hinglish" },
  { code: "hi", label: "Hindi" },
  { code: "mr", label: "Marathi" },
  { code: "gu", label: "Gujarati" },
] as const;

export function VoiceExplainer({ bullets }: { bullets: string[] }) {
  const [language, setLanguage] = useState<
    "en" | "hi" | "hinglish" | "mr" | "gu"
  >("en");
  const [voiceData, setVoiceData] = useState<VoiceResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handlePlay = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchVoiceExplanation(bullets, language);
      setVoiceData(res);
      if (res.audio_base64 && res.mime_type?.startsWith("audio/")) {
        const audio = new Audio(
          `data:${res.mime_type};base64,${res.audio_base64}`
        );
        await audio.play();
      } else if (typeof window !== "undefined" && "speechSynthesis" in window) {
        window.speechSynthesis.cancel();
        const utter = new SpeechSynthesisUtterance(res.translated_script);
        utter.lang = language === "en" ? "en-IN" : "hi-IN";
        window.speechSynthesis.speak(utter);
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Could not load voice explanation."
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="rounded-xl border border-blue-100 bg-white p-5 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-sm font-semibold text-slate-900">
            Audio & Plain-Language Explanation
          </h3>
          <p className="text-xs text-slate-500">
            Listen to your loan summary read aloud in your preferred language.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={language}
            onChange={(e) =>
              setLanguage(
                e.target.value as "en" | "hi" | "hinglish" | "mr" | "gu"
              )
            }
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700"
          >
            {LANGUAGES.map((l) => (
              <option key={l.code} value={l.code}>
                {l.label}
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={handlePlay}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
          >
            <Volume2 className="h-4 w-4" />
            {loading ? "Preparing..." : "Play Summary"}
          </button>
        </div>
      </div>

      {error && (
        <div className="mt-3 rounded-lg border border-rose-200 bg-rose-50 p-2.5 text-xs text-rose-800">
          {error}
        </div>
      )}

      {voiceData && (
        <div className="mt-3 rounded-lg bg-blue-50/70 p-3 text-xs text-slate-700">
          <span className="font-semibold text-blue-900">Spoken Script:</span>{" "}
          {voiceData.translated_script}
        </div>
      )}
    </div>
  );
}
