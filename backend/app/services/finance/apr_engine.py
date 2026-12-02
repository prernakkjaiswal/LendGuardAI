"""Deterministic True APR and Final Payable Engine powered by numpy-financial."""

import math
import numpy as np
import numpy_financial as npf

from app.schemas.audit import FinancialBreakdown
from app.schemas.loan import RateType, RepaymentFrequency, StandardizedLoanData


PERIODS_PER_YEAR: dict[RepaymentFrequency, int] = {
    RepaymentFrequency.DAILY: 365,
    RepaymentFrequency.WEEKLY: 52,
    RepaymentFrequency.MONTHLY: 12,
    RepaymentFrequency.BULLET: 1,
}


def _periods_per_year(loan: StandardizedLoanData) -> int:
    if loan.repayment_frequency == RepaymentFrequency.BULLET:
        # Bullet loans in Indian gold/emergency lending typically specify tenure in months.
        # Treat tenure_periods as months when frequency is bullet unless stated otherwise.
        return 12
    return PERIODS_PER_YEAR[loan.repayment_frequency]


def _solve_irr_bisection(cashflows: list[float]) -> float:
    """Fallback root-finder for periodic IRR on standard loan cashflows [-out, +in, ...]."""
    low, high = -0.99, 10.0

    def npv(rate: float) -> float:
        return sum(cf / ((1.0 + rate) ** idx) for idx, cf in enumerate(cashflows))

    if npv(low) * npv(high) > 0:
        return 0.0

    for _ in range(120):
        mid = (low + high) / 2.0
        val = npv(mid)
        if abs(val) < 1e-10:
            return mid
        if val > 0:
            low = mid
        else:
            high = mid
    return (low + high) / 2.0


def _compute_periodic_irr(cashflows: list[float]) -> float:
    irr_val = float(npf.irr(np.array(cashflows, dtype=float)))
    if math.isnan(irr_val) or math.isinf(irr_val) or irr_val <= -1.0:
        return _solve_irr_bisection(cashflows)
    return irr_val


def _derive_installment_schedule(loan: StandardizedLoanData) -> list[float]:
    """Build exact scheduled installment repayments (excluding deferred/closure fees)."""
    principal = loan.sanctioned_amount_inr
    n = loan.tenure_periods
    periods_yr = _periods_per_year(loan)

    if loan.stated_installment_inr is not None:
        if loan.repayment_frequency == RepaymentFrequency.BULLET:
            schedule = [0.0] * max(0, n - 1) + [float(loan.stated_installment_inr)]
            return schedule
        return [float(loan.stated_installment_inr)] * n

    annual_rate = (loan.stated_interest_rate_pct or 0.0) / 100.0
    years = n / periods_yr

    if loan.rate_type == RateType.FACTOR_RATE:
        factor = loan.factor_rate if loan.factor_rate is not None else (1.0 + annual_rate * years)
        total_repayment = principal * factor
        per_period = total_repayment / n
        return [per_period] * n

    if loan.rate_type == RateType.BULLET or loan.repayment_frequency == RepaymentFrequency.BULLET:
        total_repayment = principal * (1.0 + annual_rate * years)
        return [0.0] * max(0, n - 1) + [total_repayment]

    if loan.rate_type == RateType.FLAT:
        total_interest = principal * annual_rate * years
        per_period = (principal + total_interest) / n
        return [per_period] * n

    # Default: REDUCING balance EMI
    period_rate = annual_rate / periods_yr
    if period_rate == 0.0:
        return [principal / n] * n
    pmt = float(abs(npf.pmt(period_rate, n, -principal)))
    return [pmt] * n


def calculate_financial_breakdown(loan: StandardizedLoanData) -> FinancialBreakdown:
    """Compute exact disbursement, total payable, and True APR using numpy-financial."""
    sanctioned = round(loan.sanctioned_amount_inr, 2)
    upfront_fees = round(loan.total_upfront_deductions_inr, 2)
    deferred_fees = round(
        sum(f.amount_inr for f in loan.fees if not f.deducted_upfront),
        2,
    )
    end_charges = round(loan.end_of_term_charges_inr, 2)
    net_disbursed = round(sanctioned - upfront_fees, 2)

    schedule = _derive_installment_schedule(loan)
    total_scheduled = sum(schedule)

    cashflows = [-net_disbursed] + list(schedule)
    cashflows[-1] += deferred_fees + end_charges

    periods_yr = _periods_per_year(loan)
    period_irr = _compute_periodic_irr(cashflows)

    true_nominal_apr = round(period_irr * periods_yr * 100.0, 2)
    # Guard exponentiation against overflow on extreme predatory daily rates
    try:
        effective_decimal = math.expm1(periods_yr * math.log1p(max(period_irr, -0.999999)))
        true_effective_apr = round(min(effective_decimal * 100.0, 999999.99), 2)
    except OverflowError:
        true_effective_apr = 999999.99

    total_payable = round(sum(cashflows[1:]), 2)
    total_interest = round(max(0.0, total_scheduled - sanctioned), 2)
    total_fees_and_charges = round(upfront_fees + deferred_fees + end_charges, 2)
    representative_installment = round(schedule[-1] if loan.repayment_frequency == RepaymentFrequency.BULLET else schedule[0], 2)

    rate_gap = (
        round(true_effective_apr - loan.stated_interest_rate_pct, 2)
        if loan.stated_interest_rate_pct is not None
        else None
    )
    cost_of_credit_pct = round(((total_payable - net_disbursed) / net_disbursed) * 100.0, 2)

    return FinancialBreakdown(
        sanctioned_amount_inr=sanctioned,
        total_upfront_deductions_inr=upfront_fees,
        net_disbursed_cash_inr=net_disbursed,
        installment_amount_inr=representative_installment,
        repayment_frequency=loan.repayment_frequency.value,
        tenure_periods=loan.tenure_periods,
        total_interest_inr=total_interest,
        total_fees_and_charges_inr=total_fees_and_charges,
        total_amount_payable_inr=total_payable,
        stated_headline_rate_pct=loan.stated_interest_rate_pct,
        true_nominal_apr_pct=true_nominal_apr,
        true_effective_apr_pct=true_effective_apr,
        rate_gap_pct=rate_gap,
        cost_of_credit_pct=cost_of_credit_pct,
    )
