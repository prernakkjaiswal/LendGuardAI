"""Deterministic True APR & Final Payable math tests using numpy-financial."""

import pytest

from app.schemas.loan import FeeItem, LoanType, RateType, RepaymentFrequency, StandardizedLoanData
from app.services.finance.apr_engine import calculate_financial_breakdown


def test_reducing_loan_with_upfront_fees_increases_true_apr():
    loan = StandardizedLoanData(
        loan_type=LoanType.PERSONAL_LOAN,
        sanctioned_amount_inr=100_000,
        stated_interest_rate_pct=14.0,
        rate_type=RateType.REDUCING,
        repayment_frequency=RepaymentFrequency.MONTHLY,
        tenure_periods=12,
        fees=[
            FeeItem(name="Processing Fee", amount_inr=4_000, deducted_upfront=True),
        ],
    )
    res = calculate_financial_breakdown(loan)
    assert res.net_disbursed_cash_inr == 96_000.0
    assert res.total_upfront_deductions_inr == 4_000.0
    assert res.total_amount_payable_inr > 107_000.0
    assert res.true_effective_apr_pct > 20.0
    assert res.rate_gap_pct is not None and res.rate_gap_pct > 5.0


def test_flat_rate_loan_true_apr_nearly_doubles_headline_rate():
    loan = StandardizedLoanData(
        loan_type=LoanType.VEHICLE_LOAN,
        sanctioned_amount_inr=200_000,
        stated_interest_rate_pct=12.0,
        rate_type=RateType.FLAT,
        repayment_frequency=RepaymentFrequency.MONTHLY,
        tenure_periods=24,
    )
    res = calculate_financial_breakdown(loan)
    # 12% flat for 2 years => 48,000 interest; total payable 248,000 => ~21.6% nominal / ~23.8% effective APR
    assert res.total_interest_inr == pytest.approx(48_000.0, rel=1e-3)
    assert res.total_amount_payable_inr == pytest.approx(248_000.0, rel=1e-3)
    assert 20.0 < res.true_nominal_apr_pct < 24.0
    assert res.true_effective_apr_pct > res.true_nominal_apr_pct


def test_daily_debit_msme_factor_rate_calculation():
    loan = StandardizedLoanData(
        loan_type=LoanType.MSME_FREQUENT,
        sanctioned_amount_inr=200_000,
        factor_rate=1.28,
        rate_type=RateType.FACTOR_RATE,
        repayment_frequency=RepaymentFrequency.DAILY,
        tenure_periods=100,
        fees=[FeeItem(name="Processing Fee", amount_inr=10_000, deducted_upfront=True)],
    )
    res = calculate_financial_breakdown(loan)
    assert res.net_disbursed_cash_inr == 190_000.0
    assert res.installment_amount_inr == pytest.approx(2_560.0, rel=1e-3)
    assert res.total_amount_payable_inr == pytest.approx(256_000.0, rel=1e-3)
    assert res.true_nominal_apr_pct > 150.0


def test_gold_bullet_loan_with_upfront_deduction():
    loan = StandardizedLoanData(
        loan_type=LoanType.GOLD_LOAN,
        sanctioned_amount_inr=100_000,
        stated_interest_rate_pct=18.0,
        rate_type=RateType.BULLET,
        repayment_frequency=RepaymentFrequency.BULLET,
        tenure_periods=6,
        fees=[FeeItem(name="Valuation Fee", amount_inr=2_000, deducted_upfront=True)],
    )
    res = calculate_financial_breakdown(loan)
    assert res.net_disbursed_cash_inr == 98_000.0
    assert res.total_amount_payable_inr == pytest.approx(109_000.0, rel=1e-3)
    assert res.true_effective_apr_pct > 22.0
