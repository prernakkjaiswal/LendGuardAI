"""Audit output, RBI citation, negotiation, voice, and extension API schemas."""

from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field

from app.schemas.loan import LoanType, StandardizedLoanData


class Severity(str, Enum):
    INFO = "info"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class RbiCitation(BaseModel):
    circular_id: str
    title: str
    section: str
    excerpt: str


class RedFlag(BaseModel):
    code: str
    title: str
    severity: Severity
    explanation: str
    plain_action: str
    citations: list[RbiCitation] = Field(default_factory=list)


class FinancialBreakdown(BaseModel):
    sanctioned_amount_inr: float
    total_upfront_deductions_inr: float
    net_disbursed_cash_inr: float
    installment_amount_inr: float
    repayment_frequency: str
    tenure_periods: int
    total_interest_inr: float
    total_fees_and_charges_inr: float
    total_amount_payable_inr: float
    stated_headline_rate_pct: Optional[float] = None
    true_nominal_apr_pct: float
    true_effective_apr_pct: float
    rate_gap_pct: Optional[float] = None
    cost_of_credit_pct: float = Field(
        ...,
        description="(Total Payable - Net Disbursed) / Net Disbursed * 100",
    )


class NegotiationDraft(BaseModel):
    subject: str
    recipient_role: str
    body: str
    flagged_issues_addressed: list[str] = Field(default_factory=list)


class AlternativeScheme(BaseModel):
    scheme_name: str
    provider: str
    indicative_rate_range_pct: str
    max_ticket_inr: Optional[float] = None
    why_better: str
    estimated_savings_inr: Optional[float] = None


class PreBounceAlert(BaseModel):
    is_at_risk: bool
    scheduled_debit_inr: float
    available_balance_inr: float
    shortfall_inr: float
    hours_until_debit: int
    estimated_bounce_fee_inr: float
    recommended_action: str


class AuditResponse(BaseModel):
    audit_id: str
    loan_data: StandardizedLoanData
    financial_breakdown: FinancialBreakdown
    red_flags: list[RedFlag] = Field(default_factory=list)
    risk_score: int = Field(..., ge=0, le=100)
    risk_tier: str
    simple_total_cost_summary: str = ""
    simple_hidden_charges_list: list[str] = Field(default_factory=list)
    plain_summary_bullets: list[str] = Field(default_factory=list)
    requires_ocr_confirmation: bool = False
    negotiation_draft: NegotiationDraft
    alternative_schemes: list[AlternativeScheme] = Field(default_factory=list)
    disclaimer: str = (
        "Informational risk audit only — not formal legal advice. Verify final figures "
        "with your lender's signed RBI Key Facts Statement (KFS)."
    )


class TextAuditRequest(BaseModel):
    contract_text: str = Field(..., min_length=20)
    loan_type_hint: Optional[LoanType] = None


class OcrConfirmRequest(BaseModel):
    audit_id: Optional[str] = None
    loan_data: StandardizedLoanData


class VoiceRequest(BaseModel):
    summary_bullets: list[str] = Field(..., min_length=1)
    language: str = Field(default="hi", pattern="^(en|hi|hinglish|mr|gu)$")


class VoiceResponse(BaseModel):
    language: str
    provider_used: str
    translated_script: str
    audio_base64: Optional[str] = None
    mime_type: Optional[str] = None


class ExtensionDomItem(BaseModel):
    label: str
    checked_by_default: bool = False
    element_type: str = "checkbox"
    hidden_or_small: bool = False
    fee_mentioned_inr: Optional[float] = None


class ExtensionScanRequest(BaseModel):
    page_url: str
    page_title: str = ""
    visible_text_snippet: str = ""
    form_controls: list[ExtensionDomItem] = Field(default_factory=list)
    requested_permissions: list[str] = Field(default_factory=list)


class ExtensionFinding(BaseModel):
    code: str
    severity: Severity
    title: str
    detail: str
    recommendation: str


class ExtensionScanResponse(BaseModel):
    risk_score: int = Field(..., ge=0, le=100)
    safe_to_proceed: bool
    findings: list[ExtensionFinding] = Field(default_factory=list)
    redacted_snippet: str


class ContactRequest(BaseModel):
    name: str = Field(..., min_length=2)
    email: str = Field(..., min_length=5)
    topic: str = Field(default="General Question")
    message: str = Field(..., min_length=10)


class ContactResponse(BaseModel):
    ticket_id: str
    status: str
    message: str
