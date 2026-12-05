"""End-to-end LendGuard AI audit orchestrator & Chrome Extension DOM scanner."""

import uuid
from typing import Optional

from app.schemas.audit import (
    AuditResponse,
    ExtensionFinding,
    ExtensionScanRequest,
    ExtensionScanResponse,
    RedFlag,
    Severity,
)
from app.schemas.loan import LoanType, StandardizedLoanData
from app.services.compliance.gold_loan_rules import check_gold_loan_compliance
from app.services.compliance.kfs_rules import check_kfs_compliance
from app.services.defense.alternatives import match_formal_alternatives
from app.services.finance.apr_engine import calculate_financial_breakdown
from app.services.llm.copilot import (
    build_negotiation_draft,
    build_plain_language_summary,
    build_simple_hidden_charges_list,
    build_simple_total_cost_summary,
)
from app.services.llm.extractor import extract_standardized_loan
from app.services.rag.retriever import get_rbi_retriever
from app.services.redaction.pii_scrubber import scrub_pii


_SEVERITY_WEIGHTS = {
    Severity.INFO: 5,
    Severity.MEDIUM: 15,
    Severity.HIGH: 25,
    Severity.CRITICAL: 35,
}


def _compute_risk_score(flags: list[RedFlag]) -> tuple[int, str]:
    score = min(100, sum(_SEVERITY_WEIGHTS[f.severity] for f in flags))
    if score >= 65:
        return score, "Critical Risk"
    if score >= 35:
        return score, "High Risk"
    if score >= 15:
        return score, "Moderate Caution"
    return score, "Low Risk"


def run_audit_from_loan_data(loan: StandardizedLoanData) -> AuditResponse:
    """Execute deterministic math, compliance rules, RBI RAG citations, and borrower outputs."""
    breakdown = calculate_financial_breakdown(loan)
    flags = check_kfs_compliance(loan, breakdown) + check_gold_loan_compliance(loan)

    retriever = get_rbi_retriever()
    flags = retriever.ground_red_flags(flags)

    risk_score, risk_tier = _compute_risk_score(flags)
    simple_total_cost = build_simple_total_cost_summary(loan, breakdown)
    simple_hidden_charges = build_simple_hidden_charges_list(loan, breakdown, flags)
    summary_bullets = build_plain_language_summary(loan, breakdown, flags)
    negotiation = build_negotiation_draft(loan, breakdown, flags)
    alternatives = match_formal_alternatives(loan, breakdown)
    needs_ocr = any(c.needs_confirmation for c in loan.ocr_confidences)

    return AuditResponse(
        audit_id=str(uuid.uuid4()),
        loan_data=loan,
        financial_breakdown=breakdown,
        red_flags=flags,
        risk_score=risk_score,
        risk_tier=risk_tier,
        simple_total_cost_summary=simple_total_cost,
        simple_hidden_charges_list=simple_hidden_charges,
        plain_summary_bullets=summary_bullets,
        requires_ocr_confirmation=needs_ocr,
        negotiation_draft=negotiation,
        alternative_schemes=alternatives,
    )


def run_audit_from_text(
    raw_text: str,
    loan_type_hint: Optional[LoanType] = None,
) -> AuditResponse:
    """Scrub PII -> Extract StandardizedLoanData -> Audit."""
    redaction = scrub_pii(raw_text)
    loan = extract_standardized_loan(
        redacted_text=redaction.redacted_text,
        loan_type_hint=loan_type_hint,
        pii_redaction_count=redaction.redaction_count,
    )
    return run_audit_from_loan_data(loan)


def scan_extension_dom(req: ExtensionScanRequest) -> ExtensionScanResponse:
    """Analyze digital onboarding DOM controls & permissions for dark patterns."""
    redaction = scrub_pii(req.visible_text_snippet)
    findings: list[ExtensionFinding] = []

    for ctrl in req.form_controls:
        label_low = ctrl.label.lower()
        if ctrl.checked_by_default and any(
            kw in label_low
            for kw in ["insurance", "shield", "protect", "membership", "club", "add-on", "care"]
        ):
            findings.append(
                ExtensionFinding(
                    code="EXT_PRECHECKED_ADDON",
                    severity=Severity.HIGH,
                    title="Pre-Checked Paid Add-On Detected",
                    detail=f"Checkbox '{ctrl.label[:90]}' is pre-selected by default.",
                    recommendation="Uncheck this optional add-on before submitting your application.",
                )
            )
        if ctrl.hidden_or_small and any(
            kw in label_low for kw in ["consent", "agree", "fee", "auto-debit", "nach", "mandate"]
        ):
            findings.append(
                ExtensionFinding(
                    code="EXT_HIDDEN_CONSENT",
                    severity=Severity.CRITICAL,
                    title="Hidden or Fine-Print Consent Trap",
                    detail=f"Low-visibility consent element: '{ctrl.label[:90]}'.",
                    recommendation="Read full fee/mandate terms and demand the RBI KFS before accepting.",
                )
            )

    invasive_perms = [
        p
        for p in req.requested_permissions
        if any(k in p.lower() for k in ["contact", "sms", "call log", "gallery", "location always"])
    ]
    if invasive_perms:
        findings.append(
            ExtensionFinding(
                code="EXT_INVASIVE_PERMISSIONS",
                severity=Severity.CRITICAL,
                title="Excessive Data / Contacts / SMS Permissions",
                detail=f"Page requests sensitive access: {', '.join(invasive_perms)}.",
                recommendation="RBI Digital Lending rules bar apps from harvesting contacts/call logs.",
            )
        )

    snippet_low = redaction.redacted_text.lower()
    if "key facts statement" not in snippet_low and "kfs" not in snippet_low:
        findings.append(
            ExtensionFinding(
                code="EXT_NO_KFS_VISIBLE",
                severity=Severity.MEDIUM,
                title="No RBI Key Facts Statement (KFS) Visible on Checkout Page",
                detail="Checkout/e-sign screen does not appear to display a KFS summary.",
                recommendation="Download or request the standardized KFS sheet before clicking e-Sign.",
            )
        )

    score = min(100, sum(_SEVERITY_WEIGHTS[f.severity] for f in findings))
    return ExtensionScanResponse(
        risk_score=score,
        safe_to_proceed=score < 35,
        findings=findings,
        redacted_snippet=redaction.redacted_text[:1000],
    )
