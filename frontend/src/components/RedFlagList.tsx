import type { RedFlag, Severity } from "@/lib/types";
import { AlertTriangle, ShieldCheck } from "lucide-react";

const BADGE_STYLES: Record<Severity, string> = {
  critical: "bg-rose-100 text-rose-800 border-rose-300",
  high: "bg-amber-100 text-amber-800 border-amber-300",
  medium: "bg-yellow-100 text-yellow-800 border-yellow-300",
  info: "bg-sky-100 text-sky-800 border-sky-300",
};

export function RedFlagList({ flags }: { flags: RedFlag[] }) {
  if (flags.length === 0) {
    return (
      <div className="flex items-center gap-3 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-emerald-900">
        <ShieldCheck className="h-5 w-5 shrink-0" />
        <p className="text-sm font-medium">
          No RBI KFS or Gold Collateral red flags detected in the modeled terms.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {flags.map((flag) => (
        <div
          key={flag.code}
          className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 text-amber-600" />
              <h4 className="font-semibold text-slate-900">{flag.title}</h4>
            </div>
            <span
              className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold uppercase ${BADGE_STYLES[flag.severity]}`}
            >
              {flag.severity}
            </span>
          </div>
          <p className="mt-2 text-sm text-slate-700">{flag.explanation}</p>
          <p className="mt-2 rounded-lg bg-slate-50 px-3 py-2 text-xs font-medium text-slate-800">
            Action: {flag.plain_action}
          </p>
          {flag.citations.length > 0 && (
            <div className="mt-2 border-t border-slate-100 pt-2 text-xs text-slate-500">
              <span className="font-semibold text-slate-700">
                RBI Reference ({flag.citations[0].circular_id}):
              </span>{" "}
              {flag.citations[0].section} — {flag.citations[0].excerpt}
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
