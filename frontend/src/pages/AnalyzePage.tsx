import { useEffect, useState } from "react";
import {
  AlertCircle,
  BellRing,
  Check,
  Copy,
  FileUp,
  Landmark,
  Loader2,
  ShieldCheck,
  Sparkles,
  X,
} from "lucide-react";
import {
  analyzeLoanFile,
  analyzeLoanText,
  BACKEND_DISPLAY_URL,
  checkBackendHealth,
  checkPreBounce,
  confirmOcrReaudit,
} from "@/services/api";
import type {
  AuditResponse,
  LoanType,
  PreBounceAlert,
  StandardizedLoanData,
} from "@/services/types";
import { PaybackCards } from "@/components/PaybackCards";
import { RedFlagList } from "@/components/RedFlagList";
import { OcrConfirmPanel } from "@/components/OcrConfirmPanel";
import { VoiceExplainer } from "@/components/VoiceExplainer";

const SAMPLE_CONTRACTS: Record<
  string,
  { label: string; type: LoanType; text: string }
> = {
  gold: {
    label: "Gold Loan Trap",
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
    label: "Daily-Debit MSME Loan",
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
  personal: {
    label: "Standard Personal Loan",
    type: "personal_loan",
    text: `Personal Loan Key Facts Statement (KFS)
Sanctioned Amount: Rs 150,000
Interest Rate: 12.5% reducing
Tenure: 12 months
Processing Fee: Rs 1500 (disclosed in KFS)
Foreclosure charge: 0%
No bundled add-on insurance.`,
  },
};

function riskBadgeClass(score: number): string {
  if (score >= 65) return "bg-rose-50 text-rose-800 border-rose-200";
  if (score >= 35) return "bg-amber-50 text-amber-800 border-amber-200";
  if (score >= 15) return "bg-yellow-50 text-yellow-800 border-yellow-200";
  return "bg-emerald-50 text-emerald-800 border-emerald-200";
}

export function AnalyzePage() {
  const [contractText, setContractText] = useState(SAMPLE_CONTRACTS.gold.text);
  const [loanTypeHint, setLoanTypeHint] = useState<LoanType | "">("gold_loan");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [audit, setAudit] = useState<AuditResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copiedDraft, setCopiedDraft] = useState(false);

  const [balance, setBalance] = useState("1800");
  const [bounceAlert, setBounceAlert] = useState<PreBounceAlert | null>(null);
  const [bounceLoading, setBounceLoading] = useState(false);
  const [backendStatus, setBackendStatus] = useState<
    "checking" | "online" | "offline"
  >("checking");

  useEffect(() => {
    let active = true;
    checkBackendHealth()
      .then(() => {
        if (active) setBackendStatus("online");
      })
      .catch(() => {
        if (active) setBackendStatus("offline");
      });
    return () => {
      active = false;
    };
  }, []);

  const runAnalysis = async () => {
    if (!selectedFile && contractText.trim().length < 20) {
      setError(
        "Please upload a loan document or paste at least 20 characters of your loan agreement."
      );
      return;
    }

    setLoading(true);
    setError(null);
    setBounceAlert(null);
    try {
      const hint = loanTypeHint ? (loanTypeHint as LoanType) : undefined;
      const result = selectedFile
        ? await analyzeLoanFile(selectedFile, hint)
        : await analyzeLoanText(contractText, hint);
      setBackendStatus("online");
      setAudit(result);
    } catch (err) {
      const msg =
        err instanceof Error
          ? err.message
          : "Unable to analyze the agreement right now. Please make sure the backend server is running and try again.";
      if (msg.includes("not reachable") || msg.includes("unavailable") || msg.includes("Cannot reach")) {
        setBackendStatus("offline");
      }
      setError(msg);
    } finally {
      setLoading(false);
    }
  };

  const handleOcrConfirm = async (updated: StandardizedLoanData) => {
    if (!audit) return;
    setLoading(true);
    setError(null);
    try {
      const result = await confirmOcrReaudit(audit.audit_id, updated);
      setAudit(result);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to recalculate loan math."
      );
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
    setBounceLoading(true);
    try {
      const alert = await checkPreBounce({
        scheduled_debit_inr: audit.financial_breakdown.installment_amount_inr,
        available_balance_inr: Number(balance) || 0,
        hours_until_debit: 36,
        estimated_bounce_fee_inr: 590,
      });
      setBounceAlert(alert);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to run bounce check."
      );
    } finally {
      setBounceLoading(false);
    }
  };

  return (
    <div className="bg-slate-50/60 py-10">
      <div className="mx-auto max-w-6xl px-4 sm:px-6">
        {/* Page Header + Guided Steps */}
        <div className="rounded-2xl border border-blue-100 bg-white p-6 shadow-sm">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
                Check Your Loan Agreement
              </h1>
              <p className="mt-1.5 text-sm text-slate-600">
                Follow three quick steps to uncover hidden charges, true annual
                interest rates, and risky clauses.
              </p>
            </div>
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold ${
                backendStatus === "online"
                  ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                  : backendStatus === "offline"
                  ? "border-rose-200 bg-rose-50 text-rose-800"
                  : "border-slate-200 bg-slate-50 text-slate-600"
              }`}
            >
              <span
                className={`h-2 w-2 rounded-full ${
                  backendStatus === "online"
                    ? "bg-emerald-500"
                    : backendStatus === "offline"
                    ? "bg-rose-500"
                    : "bg-slate-400"
                }`}
              />
              {backendStatus === "online"
                ? "API Connected"
                : backendStatus === "offline"
                ? "Backend Offline"
                : "Checking API..."}
            </span>
          </div>

          {backendStatus === "offline" && (
            <div
              role="alert"
              className="mt-4 flex items-center gap-2.5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-medium text-rose-800"
            >
              <AlertCircle className="h-4 w-4 shrink-0 text-rose-600" />
              <span>
                The LoanSafe FastAPI backend is not reachable at{" "}
                <code className="font-semibold">{BACKEND_DISPLAY_URL}</code>.
                Please wait a few seconds if Render free tier is waking up, or check your backend URL.
              </span>
            </div>
          )}

          <div className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div className="rounded-xl border border-blue-100 bg-blue-50/60 p-3.5">
              <span className="text-xs font-bold uppercase tracking-wide text-blue-700">
                Step 1
              </span>
              <p className="mt-1 text-sm font-semibold text-slate-900">
                Upload PDF or Paste Text
              </p>
              <p className="mt-0.5 text-xs text-slate-600">
                Add a loan PDF, receipt image, TXT file, or load a sample below.
              </p>
            </div>
            <div className="rounded-xl border border-blue-100 bg-blue-50/60 p-3.5">
              <span className="text-xs font-bold uppercase tracking-wide text-blue-700">
                Step 2
              </span>
              <p className="mt-1 text-sm font-semibold text-slate-900">
                Click Analyze Agreement
              </p>
              <p className="mt-0.5 text-xs text-slate-600">
                Personal details are masked automatically before math & rule checks.
              </p>
            </div>
            <div className="rounded-xl border border-blue-100 bg-blue-50/60 p-3.5">
              <span className="text-xs font-bold uppercase tracking-wide text-blue-700">
                Step 3
              </span>
              <p className="mt-1 text-sm font-semibold text-slate-900">
                Wait & Review Results
              </p>
              <p className="mt-0.5 text-xs text-slate-600">
                Inspect cost cards, risk tables, and copy a lender request letter.
              </p>
            </div>
          </div>
        </div>

        {/* Input Panel */}
        <section className="mt-6 rounded-2xl border border-blue-100 bg-white p-6 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-base font-semibold text-slate-900">
              Provide Your Loan Agreement
            </h2>
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-medium text-slate-500">
                Try sample:
              </span>
              {Object.entries(SAMPLE_CONTRACTS).map(([key, sample]) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => {
                    setSelectedFile(null);
                    setContractText(sample.text);
                    setLoanTypeHint(sample.type);
                    setError(null);
                  }}
                  className="inline-flex items-center gap-1 rounded-lg border border-blue-200 bg-blue-50/70 px-3 py-1.5 text-xs font-semibold text-blue-700 transition hover:bg-blue-100"
                >
                  <Sparkles className="h-3 w-3" />
                  {sample.label}
                </button>
              ))}
            </div>
          </div>

          <div className="mt-4 grid grid-cols-1 gap-5 lg:grid-cols-3">
            <div className="lg:col-span-2">
              <label
                htmlFor="agreement-text"
                className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-500"
              >
                Paste Agreement / Key Facts Statement Text
              </label>
              <textarea
                id="agreement-text"
                rows={8}
                value={contractText}
                onChange={(e) => {
                  setSelectedFile(null);
                  setContractText(e.target.value);
                }}
                placeholder="Paste your loan agreement, sanction letter, pawn receipt, or KFS terms here..."
                className="w-full rounded-xl border border-slate-300 bg-white p-3.5 font-mono text-xs text-slate-800 transition focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100"
              />
            </div>

            <div className="flex flex-col justify-between gap-4 rounded-xl border border-dashed border-blue-200 bg-blue-50/40 p-4">
              <div>
                <label className="flex cursor-pointer flex-col items-center justify-center gap-2 rounded-lg border border-blue-100 bg-white p-4 text-center transition hover:border-blue-300 hover:bg-blue-50/50">
                  <FileUp className="h-6 w-6 text-blue-600" />
                  <span className="text-xs font-semibold text-slate-800">
                    {selectedFile
                      ? selectedFile.name
                      : "Upload PDF, Receipt Image, or TXT"}
                  </span>
                  <span className="text-[11px] text-slate-500">
                    Max 10 MB (.pdf, .png, .jpg, .webp, .txt)
                  </span>
                  <input
                    type="file"
                    accept=".pdf,.png,.jpg,.jpeg,.webp,.txt"
                    className="hidden"
                    onChange={(e) => {
                      const f = e.target.files?.[0] ?? null;
                      setSelectedFile(f);
                      setError(null);
                    }}
                  />
                </label>

                {selectedFile && (
                  <div className="mt-2 flex items-center justify-between rounded-lg bg-blue-100/70 px-3 py-1.5 text-xs text-blue-900">
                    <span className="truncate font-medium">
                      Ready: {selectedFile.name}
                    </span>
                    <button
                      type="button"
                      onClick={() => setSelectedFile(null)}
                      className="ml-2 text-blue-700 hover:text-blue-900"
                      aria-label="Clear selected file"
                    >
                      <X className="h-3.5 w-3.5" />
                    </button>
                  </div>
                )}

                <label className="mt-4 block text-xs font-semibold text-slate-700">
                  Loan Category (Optional)
                  <select
                    value={loanTypeHint}
                    onChange={(e) =>
                      setLoanTypeHint(e.target.value as LoanType | "")
                    }
                    className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-800 focus:border-blue-500 focus:outline-none"
                  >
                    <option value="">Auto-detect</option>
                    <option value="gold_loan">Gold Loan</option>
                    <option value="msme_frequent">
                      MSME Daily / Weekly Loan
                    </option>
                    <option value="lap">Loan Against Property (LAP)</option>
                    <option value="vehicle_loan">Vehicle Loan</option>
                    <option value="personal_loan">Personal Loan</option>
                  </select>
                </label>
              </div>

              <button
                type="button"
                onClick={runAnalysis}
                disabled={loading}
                className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {loading ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Analyzing Agreement...
                  </>
                ) : (
                  "Analyze Agreement"
                )}
              </button>
            </div>
          </div>

          {/* Loading Indicator */}
          {loading && (
            <div className="mt-5 flex items-center gap-3 rounded-xl border border-blue-200 bg-blue-50 p-4 text-sm text-blue-900">
              <Loader2 className="h-5 w-5 shrink-0 animate-spin text-blue-600" />
              <div>
                <p className="font-semibold">
                  Checking your loan agreement for hidden risks...
                </p>
                <p className="text-xs text-blue-700">
                  Masking personal details, computing True APR, and scanning
                  clauses.
                </p>
              </div>
            </div>
          )}

          {/* Error Banner */}
          {error && (
            <div
              role="alert"
              className="mt-5 flex items-start justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900"
            >
              <div className="flex items-start gap-2.5">
                <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" />
                <div>
                  <p className="font-semibold">Analysis could not complete</p>
                  <p className="mt-0.5 text-xs text-rose-800">{error}</p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setError(null)}
                className="text-rose-700 hover:text-rose-900"
                aria-label="Dismiss error"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          )}
        </section>

        {/* Results Section */}
        {audit && !loading && (
          <section
            aria-label="Loan analysis results"
            className="mt-8 space-y-6"
          >
            {/* Risk Score Summary Card */}
            <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-blue-100 bg-white p-5 shadow-sm">
              <div className="flex flex-wrap items-center gap-3">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-50 text-blue-600">
                  <ShieldCheck className="h-5 w-5" />
                </div>
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    LoanSafe Risk Result
                  </p>
                  <div className="mt-0.5 flex items-center gap-2.5">
                    <span className="text-lg font-bold text-slate-900">
                      Risk Score: {audit.risk_score}/100
                    </span>
                    <span
                      className={`rounded-full border px-3 py-0.5 text-xs font-bold ${riskBadgeClass(
                        audit.risk_score
                      )}`}
                    >
                      {audit.risk_tier}
                    </span>
                  </div>
                </div>
              </div>

              <span className="rounded-lg bg-blue-50 px-3 py-1.5 text-xs font-medium text-blue-800">
                Privacy Protected: {audit.loan_data.pii_redaction_count}{" "}
                personal identifier(s) masked
              </span>
            </div>

            {audit.requires_ocr_confirmation && (
              <OcrConfirmPanel
                loanData={audit.loan_data}
                onConfirm={handleOcrConfirm}
                loading={loading}
              />
            )}

            {/* Financial Breakdown Cards */}
            <PaybackCards breakdown={audit.financial_breakdown} />

            {/* Simple Total Cost & Hidden Watch-Outs */}
            {audit.simple_total_cost_summary && (
              <div className="rounded-2xl border border-blue-200 bg-blue-50/70 p-5 shadow-sm">
                <h3 className="text-base font-bold text-blue-950">
                  What You Will Actually Pay & Watch-Outs
                </h3>
                <p className="mt-2 text-sm font-medium text-slate-900">
                  {audit.simple_total_cost_summary}
                </p>
                {audit.simple_hidden_charges_list &&
                  audit.simple_hidden_charges_list.length > 0 && (
                    <div className="mt-4">
                      <p className="text-xs font-semibold uppercase tracking-wide text-rose-800">
                        Key Risks & Hidden Charges:
                      </p>
                      <ul className="mt-2 space-y-1.5 text-sm text-slate-800">
                        {audit.simple_hidden_charges_list.map((item, idx) => (
                          <li key={idx}>{item}</li>
                        ))}
                      </ul>
                    </div>
                  )}
              </div>
            )}

            {/* Hidden Risks Table & Detail Cards */}
            <div>
              <h3 className="mb-3 text-lg font-bold text-slate-900">
                Hidden Risks & Compliance Report ({audit.red_flags.length})
              </h3>
              <RedFlagList flags={audit.red_flags} />
            </div>

            {/* Plain Language Summary + Voice */}
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
              <div className="rounded-2xl border border-blue-100 bg-white p-5 shadow-sm">
                <h3 className="text-base font-semibold text-slate-900">
                  Plain-Language Summary
                </h3>
                <ul className="mt-3 list-disc space-y-2 pl-5 text-sm text-slate-700">
                  {audit.plain_summary_bullets.map((bullet, idx) => (
                    <li key={idx}>{bullet}</li>
                  ))}
                </ul>
              </div>

              <VoiceExplainer bullets={audit.plain_summary_bullets} />
            </div>

            {/* Negotiation Draft + Alternatives & Pre-Bounce */}
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
              <div className="rounded-2xl border border-blue-100 bg-white p-5 shadow-sm">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="text-base font-semibold text-slate-900">
                    1-Click Lender Clarification Letter
                  </h3>
                  <button
                    type="button"
                    onClick={handleCopyDraft}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-blue-200 bg-blue-50 px-3 py-1.5 text-xs font-semibold text-blue-700 hover:bg-blue-100"
                  >
                    {copiedDraft ? (
                      <>
                        <Check className="h-3.5 w-3.5 text-emerald-600" />
                        Copied
                      </>
                    ) : (
                      <>
                        <Copy className="h-3.5 w-3.5" />
                        Copy Letter
                      </>
                    )}
                  </button>
                </div>
                <pre className="mt-3 whitespace-pre-wrap rounded-xl bg-slate-50 p-4 font-sans text-xs leading-relaxed text-slate-700">
                  {audit.negotiation_draft.body}
                </pre>
              </div>

              <div className="space-y-6">
                <div className="rounded-2xl border border-blue-100 bg-white p-5 shadow-sm">
                  <div className="flex items-center gap-2">
                    <Landmark className="h-4 w-4 text-blue-600" />
                    <h3 className="text-base font-semibold text-slate-900">
                      Lower-Cost Regulated Alternatives
                    </h3>
                  </div>
                  {audit.alternative_schemes.length === 0 ? (
                    <p className="mt-2 text-xs text-slate-600">
                      Your effective APR falls within typical regulated credit
                      bounds.
                    </p>
                  ) : (
                    <div className="mt-3 space-y-3">
                      {audit.alternative_schemes.map((alt) => (
                        <div
                          key={alt.scheme_name}
                          className="rounded-xl border border-blue-100 bg-blue-50/60 p-3.5"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-sm font-semibold text-slate-900">
                              {alt.scheme_name}
                            </span>
                            <span className="rounded-full bg-white px-2.5 py-0.5 text-xs font-semibold text-blue-700">
                              {alt.indicative_rate_range_pct}
                            </span>
                          </div>
                          <p className="mt-1 text-xs text-slate-700">
                            {alt.why_better}
                          </p>
                          {alt.estimated_savings_inr !== null && (
                            <p className="mt-1 text-xs font-bold text-blue-800">
                              Estimated savings: ~Rs{" "}
                              {alt.estimated_savings_inr.toLocaleString("en-IN")}
                            </p>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                <div className="rounded-2xl border border-blue-100 bg-white p-5 shadow-sm">
                  <div className="flex items-center gap-2">
                    <BellRing className="h-4 w-4 text-blue-600" />
                    <h3 className="text-base font-semibold text-slate-900">
                      Auto-Debit Bounce Check
                    </h3>
                  </div>
                  <p className="mt-1 text-xs text-slate-600">
                    Next scheduled debit: Rs{" "}
                    {audit.financial_breakdown.installment_amount_inr.toLocaleString(
                      "en-IN"
                    )}
                  </p>
                  <div className="mt-3 flex flex-wrap items-center gap-2">
                    <input
                      type="number"
                      value={balance}
                      onChange={(e) => setBalance(e.target.value)}
                      placeholder="Available balance (INR)"
                      className="w-48 rounded-lg border border-slate-300 px-3 py-1.5 text-xs focus:border-blue-500 focus:outline-none"
                    />
                    <button
                      type="button"
                      onClick={handlePreBounceCheck}
                      disabled={bounceLoading}
                      className="rounded-lg bg-blue-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
                    >
                      {bounceLoading ? "Checking..." : "Check Bounce Risk"}
                    </button>
                  </div>
                  {bounceAlert && (
                    <div
                      className={`mt-3 rounded-xl p-3 text-xs ${
                        bounceAlert.is_at_risk
                          ? "border border-rose-200 bg-rose-50 text-rose-900"
                          : "border border-emerald-200 bg-emerald-50 text-emerald-900"
                      }`}
                    >
                      {bounceAlert.recommended_action}
                    </div>
                  )}
                </div>
              </div>
            </div>

            <p className="text-center text-xs text-slate-500">
              {audit.disclaimer}
            </p>
          </section>
        )}
      </div>
    </div>
  );
}
