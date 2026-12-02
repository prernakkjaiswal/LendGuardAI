"""Deterministic RBI Key Facts Statement (KFS) & pricing compliance checks."""

from app.schemas.audit import FinancialBreakdown, RedFlag, Severity
from app.schemas.loan import RateType, StandardizedLoanData


def check_kfs_compliance(
    loan: StandardizedLoanData,
    breakdown: FinancialBreakdown,
) -> list[RedFlag]:
    """Evaluate contract terms and cashflows against RBI KFS and Fair Practices rules."""
    flags: list[RedFlag] = []

    if loan.has_kfs is False:
        flags.append(
            RedFlag(
                code="KFS_MISSING",
                title="Missing RBI Key Facts Statement (KFS)",
                severity=Severity.HIGH,
                explanation=(
                    "No RBI-mandated Key Facts Statement was detected. Regulated lenders "
                    "must provide a standardized one-page KFS showing APR, fees, and total payable "
                    "before you sign."
                ),
                plain_action="Demand the official KFS sheet before accepting disbursement.",
            )
        )

    unlisted_fees = [f for f in loan.fees if f.disclosed_in_kfs is False]
    if unlisted_fees:
        total_unlisted = sum(f.amount_inr for f in unlisted_fees)
        names = ", ".join(f.name for f in unlisted_fees)
        flags.append(
            RedFlag(
                code="KFS_UNLISTED_FEES",
                title="Hidden / Unlisted Fees Not Disclosed in KFS",
                severity=Severity.CRITICAL,
                explanation=(
                    f"Found charges totaling Rs {total_unlisted:,.2f} ({names}) outside the KFS. "
                    "Under RBI KFS rules, charges not disclosed in the KFS cannot be levied "
                    "without explicit borrower consent."
                ),
                plain_action=(
                    f"Request immediate removal or refund of Rs {total_unlisted:,.2f} in unlisted charges."
                ),
            )
        )

    prechecked_addons = [f for f in loan.fees if f.consent_prechecked]
    if prechecked_addons:
        addon_total = sum(f.amount_inr for f in prechecked_addons)
        names = ", ".join(f.name for f in prechecked_addons)
        flags.append(
            RedFlag(
                code="KFS_PRECHECKED_ADDONS",
                title="Bundled Add-ons via Pre-Checked Consent",
                severity=Severity.HIGH,
                explanation=(
                    f"Optional add-ons ({names}, Rs {addon_total:,.2f}) appear pre-selected. "
                    "RBI digital lending rules prohibit opt-out consent traps."
                ),
                plain_action="Uncheck optional insurance/add-ons and ask for revised KFS.",
            )
        )

    if loan.kfs_cooling_off_days == 0:
        flags.append(
            RedFlag(
                code="KFS_NO_COOLING_OFF",
                title="Zero Cooling-Off / Exit Window",
                severity=Severity.MEDIUM,
                explanation=(
                    "Contract specifies 0 cooling-off days. RBI digital lending guidelines "
                    "require a look-up period to exit by paying principal and proportionate APR."
                ),
                plain_action="Ask the lender in writing to confirm the exit/look-up window.",
            )
        )

    if loan.penal_interest_compounded is True:
        flags.append(
            RedFlag(
                code="RBI_PENAL_CAPITALIZATION",
                title="Compounded / Capitalized Penal Interest",
                severity=Severity.HIGH,
                explanation=(
                    "Contract appears to capitalize overdue penal interest onto principal. "
                    "RBI Fair Practices directions prohibit compounding penal charges."
                ),
                plain_action="Object to compounded penal interest; only simple penal charges are permitted.",
            )
        )

    if breakdown.rate_gap_pct is not None and breakdown.rate_gap_pct >= 5.0:
        flags.append(
            RedFlag(
                code="TRUE_APR_DISCREPANCY",
                title="Large Gap Between Headline Rate and True APR",
                severity=Severity.CRITICAL if breakdown.rate_gap_pct >= 12.0 else Severity.HIGH,
                explanation=(
                    f"Lender advertises {breakdown.stated_headline_rate_pct:.2f}%, but upfront "
                    f"deductions and repayment structure push True Effective APR to "
                    f"{breakdown.true_effective_apr_pct:.2f}% (+{breakdown.rate_gap_pct:.2f}% higher)."
                ),
                plain_action="Compare total payable in rupees rather than the headline percentage.",
            )
        )

    if loan.rate_type == RateType.FACTOR_RATE or breakdown.true_effective_apr_pct >= 36.0:
        flags.append(
            RedFlag(
                code="HIGH_COST_CREDIT",
                title="High-Cost / Predatory Effective Borrowing Cost",
                severity=Severity.CRITICAL if breakdown.true_effective_apr_pct >= 50.0 else Severity.HIGH,
                explanation=(
                    f"Effective APR is {breakdown.true_effective_apr_pct:.2f}% "
                    f"(total payable Rs {breakdown.total_amount_payable_inr:,.2f} on Rs "
                    f"{breakdown.net_disbursed_cash_inr:,.2f} received in hand)."
                ),
                plain_action="Review formal bank/PMMY Mudra alternatives before committing.",
            )
        )

    if loan.foreclosure_charge_pct is not None and loan.foreclosure_charge_pct > 4.0:
        flags.append(
            RedFlag(
                code="STEEP_FORECLOSURE_PENALTY",
                title="Steep Prepayment / Foreclosure Penalty",
                severity=Severity.MEDIUM,
                explanation=(
                    f"Foreclosure charge of {loan.foreclosure_charge_pct:.1f}% makes early exit "
                    "expensive even if your cashflow improves."
                ),
                plain_action="Negotiate a zero or <=2% foreclosure cap after 6 months.",
            )
        )

    return flags
