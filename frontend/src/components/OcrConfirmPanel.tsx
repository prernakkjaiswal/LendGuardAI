import { useState } from "react";
import type { StandardizedLoanData } from "@/services/types";

export function OcrConfirmPanel({
  loanData,
  onConfirm,
  loading,
}: {
  loanData: StandardizedLoanData;
  onConfirm: (updated: StandardizedLoanData) => void;
  loading: boolean;
}) {
  const [sanctioned, setSanctioned] = useState(
    String(loanData.sanctioned_amount_inr)
  );
  const [rate, setRate] = useState(
    loanData.stated_interest_rate_pct !== null
      ? String(loanData.stated_interest_rate_pct)
      : ""
  );
  const [tenure, setTenure] = useState(String(loanData.tenure_periods));

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onConfirm({
      ...loanData,
      sanctioned_amount_inr:
        Number(sanctioned) || loanData.sanctioned_amount_inr,
      stated_interest_rate_pct: rate ? Number(rate) : null,
      tenure_periods: Number(tenure) || loanData.tenure_periods,
      ocr_confidences: loanData.ocr_confidences.map((c) => ({
        ...c,
        needs_confirmation: false,
      })),
    });
  };

  return (
    <form
      onSubmit={handleSubmit}
      className="rounded-xl border border-amber-300 bg-amber-50 p-4 shadow-sm"
    >
      <h3 className="text-sm font-semibold text-amber-900">
        Confirm Scanned Document Numbers Before Final Math
      </h3>
      <p className="mt-1 text-xs text-amber-800">
        Some scanned digits had lower OCR confidence. Verify or correct the key
        numbers below.
      </p>
      <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-3">
        <label className="text-xs font-medium text-slate-700">
          Sanctioned Amount (INR)
          <input
            type="number"
            value={sanctioned}
            onChange={(e) => setSanctioned(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
          />
        </label>
        <label className="text-xs font-medium text-slate-700">
          Stated Rate (%)
          <input
            type="number"
            step="0.01"
            value={rate}
            onChange={(e) => setRate(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
          />
        </label>
        <label className="text-xs font-medium text-slate-700">
          Tenure ({loanData.repayment_frequency} periods)
          <input
            type="number"
            value={tenure}
            onChange={(e) => setTenure(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
          />
        </label>
      </div>
      <button
        type="submit"
        disabled={loading}
        className="mt-3 rounded-lg bg-blue-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
      >
        {loading ? "Recalculating..." : "Confirm & Recalculate APR"}
      </button>
    </form>
  );
}
