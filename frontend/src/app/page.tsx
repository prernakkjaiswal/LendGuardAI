"use client";

import { useState } from "react";
import {
  FileUp,
  ShieldAlert,
  Copy,
  Check,
  Landmark,
  BellRing,
} from "lucide-react";
import {
  auditContractText,
  auditUploadedFile,
  checkPreBounce,
  confirmOcrAndReaudit,
} from "@/lib/api";
import type {
  AuditResponse,
  LoanType,
  PreBounceAlert,
  StandardizedLoanData,
} from "@/lib/types";
import { PaybackCards } from "@/components/PaybackCards";
import { RedFlagList } from "@/components/RedFlagList";
import { OcrConfirmPanel } from "@/components/OcrConfirmPanel";
import { VoiceExplainer } from "@/components/VoiceExplainer";

const SAMPLE_CONTRACTS: Record<string, { label: string; type: LoanType; text: string }> = {
  gold: {
    label: "Gold Loan Trap (Sample)",
    type: "gold_loan",
    text: `Gold Loan Pledge Receipt (No KFS provided)
Sanctioned Amount: Rs 300,000
Interest Rate: 18% bullet
Tenure: 6 months
Processing Fee: Rs 4500 (not in KFS)
Valuation Fee: Rs 2500 (not in KFS)
Gross weight: 62g, 22K gold, stone deduction not itemized
Assessed Value: Rs 350,000
LTV: 85.7%
Margin call trigger at 88%
Auction notice period: 5 days
Reserve price: 80% of market value
Surplus refund within 30 days`,
  },
  msme: {
    label: "Daily-Debit MSME Loan (Sample)",
    type: "msme_frequent",
    text: `Merchant Working Capital Facility
Key Facts Statement missing
Sanctioned Amount: Rs 200,000
Factor Rate: 1.28
Daily debit: Rs 2,560
Tenure: 100 days
Processing Fee: Rs 12000 (not disclosed in KFS)
Bundled Insurance: Rs 6000 (pre-checked auto-included)
Penal charges will be compounded daily on overdue balance.
Foreclosure charge: 8%`,
  },
};

export default function HomePage() {
  const [contractText, setContractText] = useState(SAMPLE_CONTRACTS.gold.text);
  const [loanTypeHint, setLoanTypeHint] = useState<LoanType | "">("gold_loan");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [audit, setAudit] = useState<AuditResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copiedDraft, setCopiedDraft] = useState(false);

  // Pre-bounce simulator state
  const [balance, setBalance] = useState("1800");
  const [bounceAlert, setBounceAlert] = useState<PreBounceAlert | null>(null);

  const runAudit = async () => {
    setLoading(true);
    setError(null);
    setBounceAlert(null);
    try {
      const hint = loanTypeHint ? (loanTypeHint as LoanType) : undefined;
      const result = selectedFile
        ? await auditUploadedFile(selectedFile, hint)
        : await auditContractText(contractText, hint);
      setAudit(result);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to audit loan contract."
      );
    } finally {
      setLoading(false);
    }
  };

  const handleOcrConfirm = async (updated: StandardizedLoanData) => {
    if (!audit) return;
    setLoading(true);
    try {
      const result = await confirmOcrAndReaudit(audit.audit_id, updated);
      setAudit(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Re-audit failed.");
    } finally {
      setLoading(false);
    }
  };

  const handleCopyDraft = async () => {
    if (!audit) return;
    await navigator.clipboard.writeText(audit.negotiation_draft.body);
    setCopiedDraft(true);
    setTimeout(() => setCopiedDraft(false), 2000);
  };

  const handlePreBounceCheck = async () => {
    if (!audit) return;
    const alert = await checkPreBounce({
      scheduled_debit_inr: audit.financial_breakdown.installment_amount_inr,
      available_balance_inr: Number(balance) || 0,
      hours_until_debit: 36,
      estimated_bounce_fee_inr: 590,
    });
    setBounceAlert(alert);
  };

  return (
    <main className="mx-auto max-w-6xl px-4 py-8">
      <header className="mb-8 flex flex-wrap items-center justify-between gap-4 border-b border-slate-200 pb-5">
        <div>
          <div className="flex items-center gap-2">
            <ShieldAlert className="h-7 w-7 text-indigo-700" />
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              LendGuard AI
            </h1>
            <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-semibold text-indigo-700">
              RBI KFS & Collateral Auditor
            </span>
          </div>
          <p className="mt-1 text-sm text-slate-600">
            Jargon-free loan review, deterministic True APR & Final Payable math,
            and regional voice protection for Indian borrowers.
          </p>
        </div>
      </header>

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-base font-semibold text-slate-900">
            1. Upload Loan PDF / Receipt or Paste Agreement
          </h2>
          <div className="flex flex-wrap gap-2">
            {Object.entries(SAMPLE_CONTRACTS).map(([key, sample]) => (
              <button
                key={key}
                type="button"
                onClick={() => {
                  setSelectedFile(null);
                  setContractText(sample.text);
                  setLoanTypeHint(sample.type);
                }}
                className="rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
              >
                Load {sample.label}
              </button>
            ))}
          </div>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-3">
          <div className="lg:col-span-2">
            <textarea
              rows={7}
              value={contractText}
              onChange={(e) => {
                setSelectedFile(null);
                setContractText(e.target.value);
              }}
              placeholder="Paste loan agreement, pawn ticket text, or KFS terms..."
              className="w-full rounded-xl border border-slate-300 p-3 font-mono text-xs text-slate-800 focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <div className="flex flex-col justify-between gap-3 rounded-xl border border-dashed border-slate-300 bg-slate-50 p-4">
            <div>
              <label className="flex cursor-pointer flex-col items-center justify-center gap-2 text-center">
                <FileUp className="h-6 w-6 text-indigo-600" />
                <span className="text-xs font-semibold text-slate-800">
                  {selectedFile
                    ? `Selected: ${selectedFile.name}`
                    : "Upload PDF, Pawn Receipt Image, or TXT"}
                </span>
                <input
                  type="file"
                  accept=".pdf,.png,.jpg,.jpeg,.webp,.txt"
                  className="hidden"
                  onChange={(e) => {
                    const f = e.target.files?.[0] ?? null;
                    setSelectedFile(f);
                  }}
                />
              </label>

              <label className="mt-4 block text-xs font-medium text-slate-700">
                Loan Category Hint
                <select
                  value={loanTypeHint}
                  onChange={(e) =>
                    setLoanTypeHint(e.target.value as LoanType | "")
                  }
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                >
                  <option value="">Auto-detect</option>
                  <option value="gold_loan">Gold Loan</option>
                  <option value="msme_frequent">MSME Daily / Weekly Loan</option>
                  <option value="lap">Loan Against Property (LAP)</option>
                  <option value="vehicle_loan">Vehicle Loan</option>
                  <option value="personal_loan">Personal Loan</option>
                </select>
              </label>
            </div>

            <button
              type="button"
              onClick={runAudit}
              disabled={loading}
              className="w-full rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-50"
            >
              {loading ? "Auditing Contract..." : "Run LendGuard Audit"}
            </button>
          </div>
        </div>

        {error && (
          <div className="mt-3 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">
            {error}
          </div>
        )}
      </section>

      {audit && (
        <div className="mt-8 space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-5 py-3 shadow-sm">
            <div className="flex items-center gap-3">
              <span className="text-sm font-semibold text-slate-700">
                Overall Risk Score:
              </span>
              <span className="rounded-lg bg-rose-100 px-3 py-1 text-sm font-bold text-rose-800">
                {audit.risk_score}/100 — {audit.risk_tier}
              </span>
            </div>
            <span className="text-xs text-slate-500">
              PII Scrubbed: {audit.loan_data.pii_redaction_count} personal
              identifier(s) masked before analysis
            </span>
          </div>

          {audit.requires_ocr_confirmation && (
            <OcrConfirmPanel
              loanData={audit.loan_data}
              onConfirm={handleOcrConfirm}
              loading={loading}
            />
          )}

          <PaybackCards breakdown={audit.financial_breakdown} />

          {audit.simple_total_cost_summary && (
            <section className="rounded-xl border border-indigo-200 bg-indigo-50/70 p-5 shadow-sm">
              <h3 className="text-base font-bold text-indigo-950">
                What You Will Pay & Hidden Risks (Simple Language, No Jargon)
              </h3>
              <p className="mt-2 text-sm font-medium text-slate-900">
                {audit.simple_total_cost_summary}
              </p>
              {audit.simple_hidden_charges_list &&
                audit.simple_hidden_charges_list.length > 0 && (
                  <div className="mt-4">
                    <p className="text-xs font-semibold uppercase tracking-wide text-rose-800">
                      Hidden Charges & Watch-Outs:
                    </p>
                    <ul className="mt-2 space-y-1.5 text-sm text-slate-800">
                      {audit.simple_hidden_charges_list.map((item, idx) => (
                        <li key={idx}>{item}</li>
                      ))}
                    </ul>
                  </div>
                )}
            </section>
          )}

          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h3 className="text-base font-semibold text-slate-900">
              Plain-Language Summary (Zero Legalese)
            </h3>
            <ul className="mt-3 list-disc space-y-2 pl-5 text-sm text-slate-700">
              {audit.plain_summary_bullets.map((bullet, idx) => (
                <li key={idx}>{bullet}</li>
              ))}
            </ul>
          </section>

          <VoiceExplainer bullets={audit.plain_summary_bullets} />

          <section>
            <h3 className="mb-3 text-base font-semibold text-slate-900">
              RBI Compliance & Red-Flag Report ({audit.red_flags.length})
            </h3>
            <RedFlagList flags={audit.red_flags} />
          </section>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-base font-semibold text-slate-900">
                  1-Click Negotiation Draft
                </h3>
                <button
                  type="button"
                  onClick={handleCopyDraft}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  {copiedDraft ? (
                    <>
                      <Check className="h-3.5 w-3.5 text-emerald-600" /> Copied
                    </>
                  ) : (
                    <>
                      <Copy className="h-3.5 w-3.5" /> Copy Letter
                    </>
                  )}
                </button>
              </div>
              <pre className="mt-3 whitespace-pre-wrap rounded-lg bg-slate-50 p-3 font-sans text-xs text-slate-700">
                {audit.negotiation_draft.body}
              </pre>
            </section>

            <div className="space-y-6">
              <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <div className="flex items-center gap-2">
                  <Landmark className="h-4 w-4 text-emerald-700" />
                  <h3 className="text-base font-semibold text-slate-900">
                    Regulated Credit Alternatives
                  </h3>
                </div>
                {audit.alternative_schemes.length === 0 ? (
                  <p className="mt-2 text-xs text-slate-600">
                    Effective APR is within competitive regulated bounds.
                  </p>
                ) : (
                  <div className="mt-3 space-y-3">
                    {audit.alternative_schemes.map((alt) => (
                      <div
                        key={alt.scheme_name}
                        className="rounded-lg border border-emerald-200 bg-emerald-50 p-3"
                      >
                        <div className="flex items-center justify-between">
                          <span className="text-sm font-semibold text-emerald-950">
                            {alt.scheme_name}
                          </span>
                          <span className="text-xs font-semibold text-emerald-800">
                            {alt.indicative_rate_range_pct}
                          </span>
                        </div>
                        <p className="mt-1 text-xs text-emerald-900">
                          {alt.why_better}
                        </p>
                        {alt.estimated_savings_inr !== null && (
                          <p className="mt-1 text-xs font-bold text-emerald-800">
                            Potential savings: ~Rs{" "}
                            {alt.estimated_savings_inr.toLocaleString("en-IN")}
                          </p>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </section>

              <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <div className="flex items-center gap-2">
                  <BellRing className="h-4 w-4 text-indigo-700" />
                  <h3 className="text-base font-semibold text-slate-900">
                    Pre-Bounce Defense (Account Aggregator Check)
                  </h3>
                </div>
                <p className="mt-1 text-xs text-slate-600">
                  Next scheduled debit: Rs{" "}
                  {audit.financial_breakdown.installment_amount_inr.toLocaleString(
                    "en-IN"
                  )}
                </p>
                <div className="mt-3 flex items-center gap-2">
                  <input
                    type="number"
                    value={balance}
                    onChange={(e) => setBalance(e.target.value)}
                    placeholder="Current AA Balance (INR)"
                    className="w-44 rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
                  />
                  <button
                    type="button"
                    onClick={handlePreBounceCheck}
                    className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800"
                  >
                    Check Bounce Risk
                  </button>
                </div>
                {bounceAlert && (
                  <div
                    className={`mt-3 rounded-lg p-3 text-xs ${
                      bounceAlert.is_at_risk
                        ? "border border-rose-200 bg-rose-50 text-rose-900"
                        : "border border-emerald-200 bg-emerald-50 text-emerald-900"
                    }`}
                  >
                    {bounceAlert.recommended_action}
                  </div>
                )}
              </section>
            </div>
          </div>

          <p className="text-center text-xs text-slate-500">
            {audit.disclaimer}
          </p>
        </div>
      )}
    </main>
  );
}
