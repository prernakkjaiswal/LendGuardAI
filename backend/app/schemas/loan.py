"""Unified Pydantic schemas normalizing heterogeneous loan inputs."""

from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field, model_validator


class LoanType(str, Enum):
    GOLD_LOAN = "gold_loan"
    LAP = "lap"
    VEHICLE_LOAN = "vehicle_loan"
    MSME_FREQUENT = "msme_frequent"
    PERSONAL_LOAN = "personal_loan"


class RateType(str, Enum):
    REDUCING = "reducing"
    FLAT = "flat"
    FACTOR_RATE = "factor_rate"
    BULLET = "bullet"


class RepaymentFrequency(str, Enum):
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    BULLET = "bullet"


class FeeItem(BaseModel):
    """Represents a fee or upfront/end charge found in the contract or KFS."""

    name: str = Field(..., min_length=1, description="Fee label (e.g., Processing Fee)")
    amount_inr: float = Field(..., ge=0.0, description="Charge amount in INR")
    deducted_upfront: bool = Field(
        default=True,
        description="Whether deducted from sanctioned principal before disbursement",
    )
    disclosed_in_kfs: Optional[bool] = Field(
        default=None,
        description="True if explicitly itemized in KFS; False if hidden/unlisted",
    )
    consent_prechecked: bool = Field(
        default=False,
        description="True if bundled via pre-checked/opt-out consent",
    )


class GoldCollateralTerms(BaseModel):
    """Collateral, valuation, LTV, and auction terms for Gold Loans."""

    gross_weight_grams: Optional[float] = Field(default=None, gt=0)
    stone_deduction_grams: Optional[float] = Field(default=None, ge=0)
    net_weight_grams: Optional[float] = Field(default=None, gt=0)
    purity_karat: Optional[int] = Field(default=None, ge=14, le=24)
    assessed_value_inr: Optional[float] = Field(default=None, gt=0)
    stated_ltv_pct: Optional[float] = Field(default=None, ge=0, le=150)
    margin_call_trigger_pct: Optional[float] = Field(default=None, ge=0, le=120)
    auction_notice_days: Optional[int] = Field(default=None, ge=0)
    auction_reserve_floor_pct: Optional[float] = Field(default=None, ge=0, le=100)
    auction_failed_attempts_threshold: Optional[int] = Field(default=None, ge=0)
    surplus_refund_days: Optional[int] = Field(default=None, ge=0)
    stone_deduction_itemized: Optional[bool] = Field(default=None)
    collateral_type: Optional[str] = Field(
        default=None,
        description="ornaments, coins, bullion, or gold_etf",
    )
    off_venue_private_sale: Optional[bool] = Field(
        default=None,
        description="True if contract permits unapproved private/off-venue auction sale",
    )
    bullet_compounding_or_renewal_trap: Optional[bool] = Field(
        default=None,
        description="True if bullet repayment compounds interest or levies hidden renewal fees",
    )

    @model_validator(mode="after")
    def derive_net_weight(self) -> "GoldCollateralTerms":
        if (
            self.net_weight_grams is None
            and self.gross_weight_grams is not None
            and self.stone_deduction_grams is not None
        ):
            computed = round(self.gross_weight_grams - self.stone_deduction_grams, 4)
            if computed > 0:
                self.net_weight_grams = computed
        return self


class OcrFieldConfidence(BaseModel):
    """Per-field OCR extraction confidence so low-confidence reads prompt confirmation."""

    field_name: str
    extracted_value: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    needs_confirmation: bool = False


class ExtractedClause(BaseModel):
    """A contract clause tagged for plain-language explanation or risk auditing."""

    clause_id: str
    category: str
    original_text: str
    risk_level: str = Field(default="low", pattern="^(low|medium|high|critical)$")
    plain_explanation: Optional[str] = None


class StandardizedLoanData(BaseModel):
    """Canonical schema produced by ingestion/extraction and consumed by math & rules."""

    loan_type: LoanType = LoanType.PERSONAL_LOAN
    lender_name: Optional[str] = None
    lender_regulated: Optional[bool] = Field(
        default=True,
        description="Whether lender claims RBI-regulated Bank/NBFC status",
    )
    has_kfs: Optional[bool] = Field(
        default=None,
        description="Whether an RBI Key Facts Statement was provided",
    )
    kfs_cooling_off_days: Optional[int] = Field(default=None, ge=0)

    sanctioned_amount_inr: float = Field(..., gt=0, description="Nominal loan principal")
    stated_interest_rate_pct: Optional[float] = Field(
        default=None,
        ge=0,
        le=500,
        description="Annualized headline interest rate (%) stated by lender",
    )
    factor_rate: Optional[float] = Field(
        default=None,
        gt=1.0,
        le=5.0,
        description="Factor multiplier (e.g., 1.25 means 1.25x payback)",
    )
    rate_type: RateType = RateType.REDUCING
    repayment_frequency: RepaymentFrequency = RepaymentFrequency.MONTHLY
    tenure_periods: int = Field(..., ge=1, description="Number of repayment periods")
    stated_installment_inr: Optional[float] = Field(
        default=None,
        gt=0,
        description="Installment per period (daily/weekly/monthly/bullet) if explicitly stated",
    )
    end_of_term_charges_inr: float = Field(
        default=0.0,
        ge=0.0,
        description="Closure/handling charges due at final repayment",
    )

    fees: list[FeeItem] = Field(default_factory=list)
    penal_charge_pct_per_annum: Optional[float] = Field(default=None, ge=0)
    penal_interest_compounded: Optional[bool] = Field(
        default=None,
        description="RBI prohibits capitalizing/compounding penal charges",
    )
    foreclosure_charge_pct: Optional[float] = Field(default=None, ge=0)

    gold_collateral: Optional[GoldCollateralTerms] = None
    clauses: list[ExtractedClause] = Field(default_factory=list)
    ocr_confidences: list[OcrFieldConfidence] = Field(default_factory=list)
    redacted_source_text: Optional[str] = None
    pii_redaction_count: int = Field(default=0, ge=0)

    @property
    def total_upfront_deductions_inr(self) -> float:
        return round(
            sum(f.amount_inr for f in self.fees if f.deducted_upfront),
            2,
        )

    @property
    def net_disbursed_inr(self) -> float:
        return round(self.sanctioned_amount_inr - self.total_upfront_deductions_inr, 2)

    @model_validator(mode="after")
    def validate_disbursement_positive(self) -> "StandardizedLoanData":
        if self.net_disbursed_inr <= 0:
            raise ValueError(
                "Net disbursed amount after upfront deductions must be positive."
            )
        return self
