"use client";

import { useState } from "react";
import { Volume2 } from "lucide-react";
import { fetchVernacularVoice } from "@/lib/api";
import type { VoiceResponse } from "@/lib/types";

const LANGUAGES = [
  { code: "hi", label: "Hindi" },
  { code: "hinglish", label: "Hinglish" },
  { code: "mr", label: "Marathi" },
  { code: "gu", label: "Gujarati" },
  { code: "en", label: "English" },
] as const;

export function VoiceExplainer({ bullets }: { bullets: string[] }) {
  const [language, setLanguage] = useState<
    "en" | "hi" | "hinglish" | "mr" | "gu"
  >("hinglish");
  const [voiceData, setVoiceData] = useState<VoiceResponse | null>(null);
  const [loading, setLoading] = useState(false);

  const handlePlay = async () => {
    setLoading(true);
    try {
      const res = await fetchVernacularVoice(bullets, language);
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
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-sm font-semibold text-slate-900">
            Vernacular Voice Explainer
          </h3>
          <p className="text-xs text-slate-500">
            Listen to plain-language summary via Bhashini / Sarvam AI or browser
            speech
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
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium"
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
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            <Volume2 className="h-4 w-4" />
            {loading ? "Preparing..." : "Play Explanation"}
          </button>
        </div>
      </div>

      {voiceData && (
        <div className="mt-3 rounded-lg bg-slate-50 p-3 text-xs text-slate-700">
          <span className="font-semibold text-slate-900">
            Script ({voiceData.provider_used}):
          </span>{" "}
          {voiceData.translated_script}
        </div>
      )}
    </div>
  );
}
