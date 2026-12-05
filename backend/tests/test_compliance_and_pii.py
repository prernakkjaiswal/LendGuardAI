"""Tests for RBI KFS rules, Gold Loan tiered LTV & auction rules, and PII redaction."""

import pytest

from app.schemas.loan import (
    FeeItem,
    GoldCollateralTerms,
    LoanType,
    RateType,
    RepaymentFrequency,
    StandardizedLoanData,
)
from app.services.compliance.gold_loan_rules import (
    check_gold_loan_compliance,
    gold_ltv_cap_for_amount,
)
from app.services.compliance.kfs_rules import check_kfs_compliance
from app.services.finance.apr_engine import calculate_financial_breakdown
from app.services.redaction.pii_scrubber import scrub_pii


@pytest.mark.parametrize(
    ("amount", "expected_cap"),
    [
        (100_000, 85.0),
        (250_000, 85.0),
        (300_000, 80.0),
        (500_000, 80.0),
        (750_000, 75.0),
    ],
)
def test_gold_loan_tiered_ltv_caps(amount: float, expected_cap: float):
    assert gold_ltv_cap_for_amount(amount) == expected_cap


def test_gold_loan_compliance_flags_all_violations():
    loan = StandardizedLoanData(
        loan_type=LoanType.GOLD_LOAN,
        sanctioned_amount_inr=300_000,  # cap 80%
        stated_interest_rate_pct=18.0,
        rate_type=RateType.BULLET,
        repayment_frequency=RepaymentFrequency.BULLET,
        tenure_periods=6,
        gold_collateral=GoldCollateralTerms(
            gross_weight_grams=58.0,
            stone_deduction_itemized=False,
            assessed_value_inr=350_000,  # 85.71% LTV > 80% cap
            margin_call_trigger_pct=88.0,
            auction_notice_days=5,
            auction_reserve_floor_pct=80.0,
            surplus_refund_days=30,
        ),
    )
    codes = {f.code for f in check_gold_loan_compliance(loan)}
    assert {
        "GOLD_LTV_BREACH",
        "GOLD_MARGIN_CALL_RISK",
        "GOLD_WEIGHT_DEDUCTION_UNCLEAR",
        "GOLD_SHORT_AUCTION_NOTICE",
        "GOLD_RESERVE_PRICE_VIOLATION",
        "GOLD_SURPLUS_REFUND_DELAY",
    }.issubset(codes)


def test_gold_loan_allows_85_reserve_only_after_two_failed_auctions():
    loan = StandardizedLoanData(
        loan_type=LoanType.GOLD_LOAN,
        sanctioned_amount_inr=200_000,
        stated_interest_rate_pct=12.0,
        rate_type=RateType.BULLET,
        repayment_frequency=RepaymentFrequency.BULLET,
        tenure_periods=6,
        gold_collateral=GoldCollateralTerms(
            gross_weight_grams=40.0,
            stone_deduction_grams=2.0,
            stone_deduction_itemized=True,
            assessed_value_inr=250_000,  # 80% <= 85%
            auction_notice_days=21,
            auction_reserve_floor_pct=85.0,
            auction_failed_attempts_threshold=2,
            surplus_refund_days=7,
        ),
    )
    assert check_gold_loan_compliance(loan) == []


def test_gold_loan_flags_off_venue_bullet_compounding_and_restricted_collateral():
    loan = StandardizedLoanData(
        loan_type=LoanType.GOLD_LOAN,
        sanctioned_amount_inr=150_000,
        stated_interest_rate_pct=15.0,
        rate_type=RateType.BULLET,
        repayment_frequency=RepaymentFrequency.BULLET,
        tenure_periods=6,
        gold_collateral=GoldCollateralTerms(
            gross_weight_grams=70.0,
            stone_deduction_grams=0.0,
            stone_deduction_itemized=True,
            collateral_type="coins",  # > 50g coin cap
            assessed_value_inr=250_000,
            auction_notice_days=15,
            auction_reserve_floor_pct=90.0,
            surplus_refund_days=7,
            off_venue_private_sale=True,
            bullet_compounding_or_renewal_trap=True,
        ),
    )
    codes = {f.code for f in check_gold_loan_compliance(loan)}
    assert {
        "GOLD_OFF_VENUE_AUCTION",
        "GOLD_BULLET_COMPOUNDING_TRAP",
        "GOLD_RESTRICTED_COLLATERAL",
    }.issubset(codes)


def test_kfs_rules_flag_hidden_fees_prechecked_and_penal_capitalization():
    loan = StandardizedLoanData(
        loan_type=LoanType.PERSONAL_LOAN,
        has_kfs=False,
        kfs_cooling_off_days=0,
        sanctioned_amount_inr=100_000,
        stated_interest_rate_pct=15.0,
        rate_type=RateType.FLAT,
        repayment_frequency=RepaymentFrequency.MONTHLY,
        tenure_periods=12,
        penal_interest_compounded=True,
        foreclosure_charge_pct=6.0,
        fees=[
            FeeItem(
                name="Admin Charge",
                amount_inr=4_500,
                deducted_upfront=True,
                disclosed_in_kfs=False,
                consent_prechecked=True,
            )
        ],
    )
    breakdown = calculate_financial_breakdown(loan)
    codes = {f.code for f in check_kfs_compliance(loan, breakdown)}
    assert {
        "KFS_MISSING",
        "KFS_UNLISTED_FEES",
        "KFS_PRECHECKED_ADDONS",
        "KFS_NO_COOLING_OFF",
        "RBI_PENAL_CAPITALIZATION",
        "TRUE_APR_DISCREPANCY",
        "HIGH_COST_CREDIT",
        "STEEP_FORECLOSURE_PENALTY",
    }.issubset(codes)


def test_pii_scrubber_masks_indian_identifiers_and_preserves_loan_amounts():
    sample = (
        "Borrower Name: Rajesh Kumar Sharma\n"
        "Address: 42 MG Road, Indore 452001\n"
        "PAN: ABCDE1234F, Aadhaar: 2345 6789 0123\n"
        "Phone: +91 9876543210, Email: rajesh@example.com\n"
        "Account Number: 123456789012, IFSC: SBIN0001234\n"
        "Sanctioned Amount: Rs 300000\n"
    )
    res = scrub_pii(sample)
    assert "Rajesh Kumar Sharma" not in res.redacted_text
    assert "ABCDE1234F" not in res.redacted_text
    assert "2345 6789 0123" not in res.redacted_text
    assert "9876543210" not in res.redacted_text
    assert "123456789012" not in res.redacted_text
    assert "SBIN0001234" not in res.redacted_text
    assert "rajesh@example.com" not in res.redacted_text
    assert "300000" in res.redacted_text
    assert res.redaction_count >= 7
