"""Jargon-free plain-language summary and 1-click negotiation draft generator."""

from app.schemas.audit import FinancialBreakdown, NegotiationDraft, RedFlag, Severity
from app.schemas.loan import StandardizedLoanData


def build_plain_language_summary(
    loan: StandardizedLoanData,
    breakdown: FinancialBreakdown,
    red_flags: list[RedFlag],
) -> list[str]:
    """Generate clear, non-legalese bullets grounded in verified numbers and flags."""
    bullets: list[str] = [
        (
            f"Money in hand: Out of Rs {breakdown.sanctioned_amount_inr:,.0f} sanctioned, "
            f"Rs {breakdown.total_upfront_deductions_inr:,.0f} is cut upfront, so you "
            f"actually receive Rs {breakdown.net_disbursed_cash_inr:,.0f}."
        ),
        (
            f"Total amount payable at the end: You will pay Rs {breakdown.total_amount_payable_inr:,.0f} "
            f"in total across {breakdown.tenure_periods} {breakdown.repayment_frequency} payment(s) "
            f"(Rs {breakdown.installment_amount_inr:,.0f} per {breakdown.repayment_frequency} cycle)."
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
