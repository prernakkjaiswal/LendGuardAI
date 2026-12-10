export type LoanType =
  | "gold_loan"
  | "lap"
  | "vehicle_loan"
  | "msme_frequent"
  | "personal_loan";

export type Severity = "info" | "medium" | "high" | "critical";

export interface RbiCitation {
  circular_id: string;
  title: string;
  section: string;
  excerpt: string;
}

export interface RedFlag {
  code: string;
  title: string;
  severity: Severity;
  explanation: string;
  plain_action: string;
  citations: RbiCitation[];
}

export interface FinancialBreakdown {
  sanctioned_amount_inr: number;
  total_upfront_deductions_inr: number;
  net_disbursed_cash_inr: number;
  installment_amount_inr: number;
  repayment_frequency: string;
  tenure_periods: number;
  total_interest_inr: number;
  total_fees_and_charges_inr: number;
  total_amount_payable_inr: number;
  stated_headline_rate_pct: number | null;
  true_nominal_apr_pct: number;
  true_effective_apr_pct: number;
  rate_gap_pct: number | null;
  cost_of_credit_pct: number;
}

export interface OcrFieldConfidence {
  field_name: string;
  extracted_value: string;
  confidence: number;
  needs_confirmation: boolean;
}

export interface StandardizedLoanData {
  loan_type: LoanType;
  sanctioned_amount_inr: number;
  stated_interest_rate_pct: number | null;
  rate_type: string;
  repayment_frequency: string;
  tenure_periods: number;
  stated_installment_inr: number | null;
  pii_redaction_count: number;
  ocr_confidences: OcrFieldConfidence[];
  [key: string]: unknown;
}

export interface NegotiationDraft {
  subject: string;
  recipient_role: string;
  body: string;
  flagged_issues_addressed: string[];
}

export interface AlternativeScheme {
  scheme_name: string;
  provider: string;
  indicative_rate_range_pct: string;
  max_ticket_inr: number | null;
  why_better: string;
  estimated_savings_inr: number | null;
}

export interface AuditResponse {
  audit_id: string;
  loan_data: StandardizedLoanData;
  financial_breakdown: FinancialBreakdown;
  red_flags: RedFlag[];
  risk_score: number;
  risk_tier: string;
  simple_total_cost_summary?: string;
  simple_hidden_charges_list?: string[];
  plain_summary_bullets: string[];
  requires_ocr_confirmation: boolean;
  negotiation_draft: NegotiationDraft;
  alternative_schemes: AlternativeScheme[];
  disclaimer: string;
}

export interface VoiceResponse {
  language: string;
  provider_used: string;
  translated_script: string;
  audio_base64: string | null;
  mime_type: string | null;
}

export interface PreBounceAlert {
  is_at_risk: boolean;
  scheduled_debit_inr: number;
  available_balance_inr: number;
  shortfall_inr: number;
  hours_until_debit: number;
  estimated_bounce_fee_inr: number;
  recommended_action: string;
}

export interface ContactPayload {
  name: string;
  email: string;
  topic: string;
  message: string;
}

export interface ContactResponse {
  ticket_id: string;
  status: string;
  message: string;
}
