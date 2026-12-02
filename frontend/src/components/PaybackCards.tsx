import type { FinancialBreakdown } from "@/lib/types";

const formatINR = (amount: number) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(amount);

export function PaybackCards({
  breakdown,
}: {
  breakdown: FinancialBreakdown;
}) {
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
          Sanctioned vs. Cash in Hand
        </p>
        <p className="mt-1 text-2xl font-bold text-slate-900">
          {formatINR(breakdown.net_disbursed_cash_inr)}
        </p>
        <p className="mt-1 text-xs text-slate-600">
          Sanctioned {formatINR(breakdown.sanctioned_amount_inr)} minus{" "}
          <span className="font-semibold text-rose-600">
            {formatINR(breakdown.total_upfront_deductions_inr)}
          </span>{" "}
          upfront cuts
        </p>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
          Total Amount Payable at End
        </p>
        <p className="mt-1 text-2xl font-bold text-indigo-700">
          {formatINR(breakdown.total_amount_payable_inr)}
        </p>
        <p className="mt-1 text-xs text-slate-600">
          {breakdown.tenure_periods} {breakdown.repayment_frequency} payments of{" "}
          {formatINR(breakdown.installment_amount_inr)}
        </p>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
          True Effective APR
        </p>
        <p className="mt-1 text-2xl font-bold text-rose-700">
          {breakdown.true_effective_apr_pct.toFixed(2)}%
        </p>
        <p className="mt-1 text-xs text-slate-600">
          {breakdown.stated_headline_rate_pct !== null
            ? `Advertised: ${breakdown.stated_headline_rate_pct.toFixed(2)}% (Gap: +${(breakdown.rate_gap_pct ?? 0).toFixed(2)}%)`
            : `Nominal APR: ${breakdown.true_nominal_apr_pct.toFixed(2)}%`}
        </p>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
          Total Interest & Charges
        </p>
        <p className="mt-1 text-2xl font-bold text-slate-900">
          {formatINR(
            breakdown.total_interest_inr + breakdown.total_fees_and_charges_inr
          )}
        </p>
        <p className="mt-1 text-xs text-slate-600">
          Cost of credit: {breakdown.cost_of_credit_pct.toFixed(1)}% over net cash
        </p>
      </div>
    </div>
  );
}
