"""Formal credit alternative matcher (PMMY Mudra & regulated bank schemes)."""

import numpy_financial as npf

from app.schemas.audit import AlternativeScheme, FinancialBreakdown
from app.schemas.loan import LoanType, StandardizedLoanData


def _estimate_reducing_savings(
    principal: float,
    months: int,
    reference_annual_rate_pct: float,
    current_total_payable: float,
) -> float:
    r = (reference_annual_rate_pct / 100.0) / 12.0
    pmt = float(abs(npf.pmt(r, max(months, 1), -principal)))
    ref_total = pmt * max(months, 1)
    return round(max(0.0, current_total_payable - ref_total), 2)


def match_formal_alternatives(
    loan: StandardizedLoanData,
    breakdown: FinancialBreakdown,
) -> list[AlternativeScheme]:
    """Recommend lower-cost regulated Indian schemes when True APR is high."""
    if breakdown.true_effective_apr_pct < 18.0 and loan.loan_type != LoanType.MSME_FREQUENT:
        return []

    principal = loan.sanctioned_amount_inr
    approx_months = max(
        1,
        loan.tenure_periods
        if loan.repayment_frequency.value == "monthly"
        else (
            round(loan.tenure_periods / 4)
            if loan.repayment_frequency.value == "weekly"
            else round(loan.tenure_periods / 30)
        ),
    )

    alternatives: list[AlternativeScheme] = []

    if principal <= 50_000:
        alternatives.append(
            AlternativeScheme(
                scheme_name="PMMY Mudra — Shishu Loan",
                provider="Public Sector Banks / RRBs / Regulated MFIs",
                indicative_rate_range_pct="9.5% - 14.0% p.a.",
                max_ticket_inr=50_000.0,
                why_better="Collateral-free micro-enterprise credit with zero or minimal processing fee.",
                estimated_savings_inr=_estimate_reducing_savings(
                    principal, approx_months, 12.0, breakdown.total_amount_payable_inr
                ),
            )
        )
    elif principal <= 500_000:
        alternatives.append(
            AlternativeScheme(
                scheme_name="PMMY Mudra — Kishore Loan",
                provider="Public & Private Scheduled Commercial Banks",
                indicative_rate_range_pct="10.0% - 15.5% p.a.",
                max_ticket_inr=500_000.0,
                why_better="Regulated monthly EMI instead of high-APR daily/weekly factor-rate debits.",
                estimated_savings_inr=_estimate_reducing_savings(
                    principal, approx_months, 13.0, breakdown.total_amount_payable_inr
                ),
            )
        )
    elif principal <= 1_000_000:
        alternatives.append(
            AlternativeScheme(
                scheme_name="PMMY Mudra — Tarun Loan",
                provider="Scheduled Commercial Banks / SIDBI Partners",
                indicative_rate_range_pct="10.5% - 16.0% p.a.",
                max_ticket_inr=1_000_000.0,
                why_better="Lower reducing-balance APR and full RBI KFS fee transparency.",
                estimated_savings_inr=_estimate_reducing_savings(
                    principal, approx_months, 13.5, breakdown.total_amount_payable_inr
                ),
            )
        )

    if loan.loan_type == LoanType.GOLD_LOAN:
        alternatives.append(
            AlternativeScheme(
                scheme_name="PSU Bank Priority / Agricultural Gold Loan",
                provider="SBI / Bank of Baroda / Canara Bank",
                indicative_rate_range_pct="8.75% - 11.50% p.a.",
                max_ticket_inr=None,
                why_better="Significantly lower interest rate and strict RBI 90% auction reserve & 7-day surplus rules.",
                estimated_savings_inr=_estimate_reducing_savings(
                    principal, approx_months, 10.5, breakdown.total_amount_payable_inr
                ),
            )
        )

    return alternatives
