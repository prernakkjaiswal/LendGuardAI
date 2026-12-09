import { useState } from "react";
import type { RedFlag, Severity } from "@/services/types";
import { AlertTriangle, LayoutList, ShieldCheck, Table2 } from "lucide-react";

const BADGE_STYLES: Record<Severity, string> = {
  critical: "bg-rose-50 text-rose-800 border-rose-200",
  high: "bg-amber-50 text-amber-800 border-amber-200",
  medium: "bg-yellow-50 text-yellow-800 border-yellow-200",
  info: "bg-blue-50 text-blue-800 border-blue-200",
};

export function RedFlagList({ flags }: { flags: RedFlag[] }) {
  const [viewMode, setViewMode] = useState<"table" | "cards">("table");

  if (flags.length === 0) {
    return (
      <div className="flex items-center gap-3 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-emerald-900">
        <ShieldCheck className="h-5 w-5 shrink-0" />
        <p className="text-sm font-medium">
          No hidden fees, KFS gaps, or unfair collateral traps were detected in
          the reviewed terms.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-end gap-2">
        <button
          type="button"
          onClick={() => setViewMode("table")}
          className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold transition ${
            viewMode === "table"
              ? "border-blue-600 bg-blue-600 text-white"
              : "border-slate-200 bg-white text-slate-700 hover:bg-blue-50"
          }`}
        >
          <Table2 className="h-3.5 w-3.5" />
          Table View
        </button>
        <button
          type="button"
          onClick={() => setViewMode("cards")}
          className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold transition ${
            viewMode === "cards"
              ? "border-blue-600 bg-blue-600 text-white"
              : "border-slate-200 bg-white text-slate-700 hover:bg-blue-50"
          }`}
        >
          <LayoutList className="h-3.5 w-3.5" />
          Card View
        </button>
      </div>

      {viewMode === "table" ? (
        <div className="overflow-hidden rounded-xl border border-blue-100 bg-white shadow-sm">
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-sm">
              <thead className="bg-blue-50/70 text-xs font-semibold uppercase tracking-wide text-slate-700">
                <tr>
                  <th className="px-4 py-3">Hidden Risk</th>
                  <th className="px-4 py-3">Severity</th>
                  <th className="px-4 py-3">What Was Found</th>
                  <th className="px-4 py-3">Recommended Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {flags.map((flag) => (
                  <tr key={flag.code} className="align-top hover:bg-blue-50/30">
                    <td className="px-4 py-3.5 font-semibold text-slate-900">
                      <div>{flag.title}</div>
                      {flag.citations.length > 0 && (
                        <div className="mt-1 text-[11px] font-medium text-blue-700">
                          Ref: {flag.citations[0].circular_id}
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-3.5">
                      <span
                        className={`inline-block rounded-full border px-2.5 py-0.5 text-xs font-semibold uppercase ${BADGE_STYLES[flag.severity]}`}
                      >
                        {flag.severity}
                      </span>
                    </td>
                    <td className="px-4 py-3.5 text-xs leading-relaxed text-slate-700">
                      {flag.explanation}
                    </td>
                    <td className="px-4 py-3.5 text-xs font-medium leading-relaxed text-slate-800">
                      {flag.plain_action}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <div className="space-y-3">
          {flags.map((flag) => (
            <div
              key={flag.code}
              className="rounded-xl border border-blue-100 bg-white p-4 shadow-sm"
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
              <p className="mt-2 rounded-lg bg-blue-50/70 px-3 py-2 text-xs font-medium text-slate-800">
                Recommended Action: {flag.plain_action}
              </p>
              {flag.citations.length > 0 && (
                <div className="mt-2 border-t border-slate-100 pt-2 text-xs text-slate-500">
                  <span className="font-semibold text-blue-700">
                    Rule Reference ({flag.citations[0].circular_id}):
                  </span>{" "}
                  {flag.citations[0].section} — {flag.citations[0].excerpt}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
