"""Jargon-free plain-language summary and 1-click negotiation draft generator."""

from app.schemas.audit import FinancialBreakdown, NegotiationDraft, RedFlag, Severity
from app.schemas.loan import StandardizedLoanData


def _format_inr(value: float) -> str:
    return f"Rs. {value:,.0f}"


def build_simple_total_cost_summary(
    loan: StandardizedLoanData,
    breakdown: FinancialBreakdown,
) -> str:
    """Return a single jargon-free sentence stating final payable and every included charge."""
    charge_parts: list[str] = [
        f"Money You Received {_format_inr(breakdown.net_disbursed_cash_inr)}",
        f"Interest {_format_inr(breakdown.total_interest_inr)}",
    ]
    for fee in loan.fees:
        if fee.amount_inr > 0:
            note = "cut upfront" if fee.deducted_upfront else "paid at end"
            charge_parts.append(f"{fee.name} {_format_inr(fee.amount_inr)} ({note})")
    if loan.end_of_term_charges_inr > 0:
        charge_parts.append(
            f"Closure / End Charges {_format_inr(loan.end_of_term_charges_inr)}"
        )

    charges_text = " + ".join(charge_parts)
    extra_cost = max(0.0, breakdown.total_amount_payable_inr - breakdown.net_disbursed_cash_inr)
    return (
        f"In the end, you have to pay {_format_inr(breakdown.total_amount_payable_inr)} "
        f"(for {_format_inr(breakdown.net_disbursed_cash_inr)} cash received in hand — "
        f"{_format_inr(extra_cost)} extra total cost), which includes all charges: "
        f"{charges_text}."
    )


def build_simple_hidden_charges_list(
    loan: StandardizedLoanData,
    breakdown: FinancialBreakdown,
    red_flags: list[RedFlag],
) -> list[str]:
    """Explain hidden fees and collateral traps as simple numbered everyday points (zero jargon)."""
    items: list[str] = []
    codes = {f.code for f in red_flags}

    unlisted_fees = [f for f in loan.fees if f.disclosed_in_kfs is False]
    if unlisted_fees:
        fee_list = ", ".join(f"{f.name} ({_format_inr(f.amount_inr)})" for f in unlisted_fees)
        items.append(
            f"Hidden fees not shown clearly upfront: {fee_list} were added outside the main 1-page cost sheet."
        )

    if "GOLD_BULLET_COMPOUNDING_TRAP" in codes:
        items.append(
            "Renewal / extra compounding charge: If you cannot pay the full lump sum on the end date, extra interest and hidden renewal fees will be added."
        )

    collateral_risks: list[str] = []
    if "GOLD_SHORT_AUCTION_NOTICE" in codes and loan.gold_collateral:
        collateral_risks.append(
            f"only {loan.gold_collateral.auction_notice_days} days' notice instead of 14+ days"
        )
    if "GOLD_RESERVE_PRICE_VIOLATION" in codes and loan.gold_collateral:
        collateral_risks.append(
            f"selling as low as {loan.gold_collateral.auction_reserve_floor_pct:.0f}% of market value instead of 90%"
        )
    if "GOLD_OFF_VENUE_AUCTION" in codes:
        collateral_risks.append("private off-venue sale without open bidding")
    if collateral_risks:
        items.append(
            "Your pledged gold/collateral can be taken and sold unfairly if not paid on time ("
            + "; ".join(collateral_risks)
            + ")."
        )

    if "GOLD_LTV_BREACH" in codes or "GOLD_MARGIN_CALL_RISK" in codes:
        items.append(
            "Sudden extra cash demand if gold prices fall: Because the loan amount is too close to your gold's value, you can be asked to pay emergency cash immediately or lose your gold."
        )

    if "GOLD_WEIGHT_DEDUCTION_UNCLEAR" in codes:
        items.append(
            "Unclear gold weight check: Stone or non-gold weight was not separated clearly, which can reduce the fair value of your gold."
        )

    if "GOLD_SURPLUS_REFUND_DELAY" in codes:
        items.append(
            "Delay in returning leftover money: If your gold sells for more than you owe, the lender can delay returning your extra money past the 7-working-day rule."
        )

    if "GOLD_RESTRICTED_COLLATERAL" in codes:
        items.append(
            "Disallowed gold item or weight limit crossed: RBI caps jewellery at 1 kg and bank coins at 50g, and does not allow gold bars or gold ETFs."
        )

    if "KFS_PRECHECKED_ADDONS" in codes:
        addons = ", ".join(f.name for f in loan.fees if f.consent_prechecked) or "optional insurance/add-on"
        items.append(
            f"Pre-ticked paid extras: {addons} was auto-selected without asking you clearly."
        )

    if "RBI_PENAL_CAPITALIZATION" in codes:
        items.append(
            "Late fee charged with interest on top: If you pay late, penalty charges are added to your loan and charged more interest (not allowed by RBI)."
        )

    if "STEEP_FORECLOSURE_PENALTY" in codes and loan.foreclosure_charge_pct is not None:
        items.append(
            f"High early-closing fee: Closing the loan early costs an extra {loan.foreclosure_charge_pct:.1f}% penalty."
        )

    if "KFS_MISSING" in codes:
        items.append(
            "Missing 1-page official summary sheet (KFS): Without this sheet, extra fees can be charged later without your clear agreement."
        )

    if "HIGH_COST_CREDIT" in codes or "TRUE_APR_DISCREPANCY" in codes:
        items.append(
            f"Real yearly cost is very high ({breakdown.true_effective_apr_pct:.1f}% per year) once all upfront cuts and payment frequency are included."
        )

    if not items:
        items.append("No hidden fees or unfair collateral traps were found in the checked terms.")

    return [f"{idx}. {text}" for idx, text in enumerate(items, start=1)]


def build_plain_language_summary(
    loan: StandardizedLoanData,
    breakdown: FinancialBreakdown,
    red_flags: list[RedFlag],
) -> list[str]:
    """Generate clear, non-legalese bullets grounded in verified numbers and flags."""
    total_cost_line = build_simple_total_cost_summary(loan, breakdown)
    bullets: list[str] = [
        (
            f"Money in hand: Out of Rs {breakdown.sanctioned_amount_inr:,.0f} sanctioned, "
            f"Rs {breakdown.total_upfront_deductions_inr:,.0f} is cut upfront, so you "
            f"actually receive Rs {breakdown.net_disbursed_cash_inr:,.0f}."
        ),
        (
            f"Total amount payable at the end: {total_cost_line}"
        ),
        (
            f"True borrowing cost (APR): Your True Effective APR is {breakdown.true_effective_apr_pct:.2f}%"
            + (
                f" compared to the advertised {breakdown.stated_headline_rate_pct:.2f}%."
                if breakdown.stated_headline_rate_pct is not None
                else "."
            )
        ),
    ]

    if red_flags:
        critical_or_high = [
            f for f in red_flags if f.severity in (Severity.CRITICAL, Severity.HIGH)
        ]
        top_flags = critical_or_high[:3] if critical_or_high else red_flags[:2]
        for flag in top_flags:
            bullets.append(f"Watch out — {flag.title}: {flag.plain_action}")
    else:
        bullets.append(
            "No major RBI KFS or collateral red flags detected from the extracted terms."
        )

    return bullets


def build_negotiation_draft(
    loan: StandardizedLoanData,
    breakdown: FinancialBreakdown,
    red_flags: list[RedFlag],
) -> NegotiationDraft:
    """Create a 1-click borrower counter-request citing flagged KFS/RBI issues."""
    issues = [f.title for f in red_flags]
    if not red_flags:
        return NegotiationDraft(
            subject="Request for Signed RBI Key Facts Statement (KFS) Confirmation",
            recipient_role="Branch Manager / Grievance Redressal Officer",
            body=(
                "Dear Team,\n\n"
                f"Before executing the {loan.loan_type.value.replace('_', ' ')} for "
                f"Rs {breakdown.sanctioned_amount_inr:,.0f}, please share the final signed "
                "Key Facts Statement (KFS) confirming net disbursement of "
                f"Rs {breakdown.net_disbursed_cash_inr:,.0f}, total repayment of "
                f"Rs {breakdown.total_amount_payable_inr:,.0f}, and zero undisclosed charges.\n\n"
                "Regards,\n[Borrower Name]"
            ),
            flagged_issues_addressed=[],
        )

    numbered_requests = "\n".join(
        f"{idx}. {flag.title}: {flag.plain_action}"
        for idx, flag in enumerate(red_flags, start=1)
    )

    body = (
        "Subject: Request for KFS Clarification & Fair Term Revision Prior to Loan Execution\n\n"
        "Dear Branch Manager / Credit Officer,\n\n"
        f"I am reviewing the proposed {loan.loan_type.value.replace('_', ' ')} of "
        f"Rs {breakdown.sanctioned_amount_inr:,.0f} (Net Disbursement: "
        f"Rs {breakdown.net_disbursed_cash_inr:,.0f}; Total Payable: "
        f"Rs {breakdown.total_amount_payable_inr:,.0f}; Computed Effective APR: "
        f"{breakdown.true_effective_apr_pct:.2f}%).\n\n"
        "In line with RBI Key Facts Statement (KFS) and Fair Practices guidelines, "
        "please resolve the following items before final signing:\n\n"
        f"{numbered_requests}\n\n"
        "Please issue an updated one-page KFS reflecting these corrections so I can proceed.\n\n"
        "Sincerely,\n[Borrower Name]"
    )

    return NegotiationDraft(
        subject="Request for RBI KFS Clarification & Fee/Term Revision",
        recipient_role="Branch Manager / Lender Grievance Officer",
        body=body,
        flagged_issues_addressed=issues,
    )
