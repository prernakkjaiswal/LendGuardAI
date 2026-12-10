"""Pluggable contract-to-StandardizedLoanData extractor (Heuristic, API LLM, or LoRA)."""

import json
import re
from typing import Optional

import httpx

from app.core.config import get_settings
from app.schemas.loan import (
    ExtractedClause,
    FeeItem,
    GoldCollateralTerms,
    LoanType,
    RateType,
    RepaymentFrequency,
    StandardizedLoanData,
)


def _parse_inr(pattern: str, text: str) -> Optional[float]:
    match = re.search(pattern, text, flags=re.IGNORECASE)
    if not match:
        return None
    raw = match.group(1).replace(",", "").strip()
    try:
        return float(raw)
    except ValueError:
        return None


def _parse_int(pattern: str, text: str) -> Optional[int]:
    val = _parse_inr(pattern, text)
    return int(round(val)) if val is not None else None


def _detect_loan_type(text: str, hint: Optional[LoanType] = None) -> LoanType:
    if hint is not None:
        return hint
    lower = text.lower()
    if any(k in lower for k in ["gold loan", "pawn", "ornament", "carat", "karat", "ltv", "auction"]):
        return LoanType.GOLD_LOAN
    if any(k in lower for k in ["daily debit", "weekly debit", "factor rate", "merchant cash", "shopkeeper", "working capital"]):
        return LoanType.MSME_FREQUENT
    if any(k in lower for k in ["loan against property", "mortgage", "immovable property"]):
        return LoanType.LAP
    if any(k in lower for k in ["vehicle loan", "hypothecation", "chasis", "chassis", "two-wheeler", "auto loan"]):
        return LoanType.VEHICLE_LOAN
    return LoanType.PERSONAL_LOAN


def extract_loan_data_heuristic(
    redacted_text: str,
    loan_type_hint: Optional[LoanType] = None,
    pii_redaction_count: int = 0,
) -> StandardizedLoanData:
    """Deterministic pattern extractor producing strict StandardizedLoanData from Indian loan text."""
    lower = redacted_text.lower()
    loan_type = _detect_loan_type(redacted_text, loan_type_hint)

    sanctioned = (
        _parse_inr(
            r"(?:sanctioned\s*amount|loan\s*amount|principal\s*amount|principal)\s*[:\-]?\s*(?:rs\.?|inr|₹)?\s*([\d,]+(?:\.\d+)?)",
            redacted_text,
        )
        or _parse_inr(r"(?:rs\.?|inr|₹)\s*([\d,]+(?:\.\d+)?)", redacted_text)
        or 100000.0
    )

    stated_rate = _parse_inr(
        r"(?:interest\s*rate|rate\s*of\s*interest|headline\s*rate|stated\s*rate|roi)\s*[:\-]?\s*([\d.]+)\s*%",
        redacted_text,
    )
    factor_rate = _parse_inr(
        r"(?:factor\s*rate|multiplier)\s*[:\-]?\s*([1-4]\.\d+)",
        redacted_text,
    )

    # Frequency & rate type
    if "daily" in lower:
        freq = RepaymentFrequency.DAILY
    elif "weekly" in lower:
        freq = RepaymentFrequency.WEEKLY
    elif "bullet" in lower:
        freq = RepaymentFrequency.BULLET
    else:
        freq = RepaymentFrequency.MONTHLY

    if factor_rate is not None or "factor rate" in lower:
        rate_type = RateType.FACTOR_RATE
    elif freq == RepaymentFrequency.BULLET or "bullet" in lower:
        rate_type = RateType.BULLET
    elif "flat" in lower:
        rate_type = RateType.FLAT
    else:
        rate_type = RateType.REDUCING

    # Tenure extraction
    tenure_days = _parse_int(r"(?:tenure|duration|term)\s*[:\-]?\s*(\d+)\s*days?", redacted_text)
    tenure_weeks = _parse_int(r"(?:tenure|duration|term)\s*[:\-]?\s*(\d+)\s*weeks?", redacted_text)
    tenure_months = _parse_int(r"(?:tenure|duration|term)\s*[:\-]?\s*(\d+)\s*months?", redacted_text)
    if freq == RepaymentFrequency.DAILY and tenure_days:
        tenure_periods = tenure_days
    elif freq == RepaymentFrequency.WEEKLY and tenure_weeks:
        tenure_periods = tenure_weeks
    elif tenure_months:
        tenure_periods = tenure_months
    elif tenure_days:
        tenure_periods = max(1, round(tenure_days / 30))
    else:
        tenure_periods = 12

    stated_installment = _parse_inr(
        r"(?:emi|installment|daily\s*debit|weekly\s*debit|repayment\s*amount)\s*[:\-]?\s*(?:rs\.?|inr|₹)?\s*([\d,]+(?:\.\d+)?)",
        redacted_text,
    )

    # Fees detection
    fees: list[FeeItem] = []
    fee_specs = [
        ("Processing Fee", r"processing\s*(?:fee|charge)s?\s*[:\-]?\s*(?:rs\.?|inr|₹)?\s*([\d,]+(?:\.\d+)?)"),
        ("Valuation / Assay Fee", r"(?:valuation|appraisal|assay)\s*(?:fee|charge)s?\s*[:\-]?\s*(?:rs\.?|inr|₹)?\s*([\d,]+(?:\.\d+)?)"),
        ("Bundled Insurance", r"(?:insurance|shield|protection)\s*(?:fee|premium|charge)s?\s*[:\-]?\s*(?:rs\.?|inr|₹)?\s*([\d,]+(?:\.\d+)?)"),
        ("Documentation / Platform Fee", r"(?:documentation|platform|admin|convenience)\s*(?:fee|charge)s?\s*[:\-]?\s*(?:rs\.?|inr|₹)?\s*([\d,]+(?:\.\d+)?)"),
    ]
    for label, pat in fee_specs:
        amt = _parse_inr(pat, redacted_text)
        running_fees = sum(f.amount_inr for f in fees)
        if amt and amt > 0 and (running_fees + amt) < sanctioned:
            is_unlisted = any(
                marker in lower
                for marker in ["not in kfs", "unlisted", "additional charge", "hidden", "not disclosed in kfs"]
            )
            prechecked = "pre-checked" in lower or "prechecked" in lower or (
                "insurance" in label.lower() and "auto-included" in lower
            )
            fees.append(
                FeeItem(
                    name=label,
                    amount_inr=amt,
                    deducted_upfront=True,
                    disclosed_in_kfs=False if is_unlisted else True,
                    consent_prechecked=prechecked,
                )
            )

    has_kfs: Optional[bool] = None
    if "no kfs" in lower or "without kfs" in lower or "kfs not provided" in lower:
        has_kfs = False
    elif "key facts statement" in lower or "kfs" in lower:
        has_kfs = True

    cooling_days = _parse_int(r"cooling[\s\-]*off\s*(?:period)?\s*[:\-]?\s*(\d+)\s*days?", redacted_text)
    foreclosure_pct = _parse_inr(r"foreclosure\s*(?:charge|fee|penalty)?\s*[:\-]?\s*([\d.]+)\s*%", redacted_text)
    penal_compounded = True if ("compound" in lower and "penal" in lower) or "capitalize penal" in lower else None

    gold_terms: Optional[GoldCollateralTerms] = None
    if loan_type == LoanType.GOLD_LOAN:
        gross_w = _parse_inr(r"gross\s*weight\s*[:\-]?\s*([\d.]+)\s*g", redacted_text)
        stone_w = _parse_inr(r"stone\s*(?:deduction|weight)\s*[:\-]?\s*([\d.]+)\s*g", redacted_text)
        net_w = _parse_inr(r"net\s*weight\s*[:\-]?\s*([\d.]+)\s*g", redacted_text)
        purity = _parse_int(r"(\d{2})\s*(?:k|kt|karat|carat)", redacted_text)
        assessed = _parse_inr(r"(?:assessed\s*value|gold\s*value|collateral\s*value)\s*[:\-]?\s*(?:rs\.?|inr|₹)?\s*([\d,]+(?:\.\d+)?)", redacted_text)
        ltv = _parse_inr(r"(?:ltv|loan[\s\-]*to[\s\-]*value)\s*[:\-]?\s*([\d.]+)\s*%", redacted_text)
        margin_call = _parse_inr(r"margin\s*call\s*(?:trigger|at)?\s*[:\-]?\s*([\d.]+)\s*%", redacted_text)
        notice_days = _parse_int(r"auction\s*notice\s*(?:period)?\s*[:\-]?\s*(\d+)\s*days?", redacted_text)
        reserve_pct = _parse_inr(r"reserve\s*price\s*[:\-]?\s*([\d.]+)\s*%", redacted_text)
        surplus_days = _parse_int(r"surplus\s*(?:refund)?\s*(?:within)?\s*(\d+)\s*(?:working\s*)?days?", redacted_text)
        stone_itemized = False if "stone deduction not itemized" in lower or (gross_w is not None and net_w is None and stone_w is None) else True
        if any(k in lower for k in ["primary bullion", "gold bar", "bullion"]):
            collateral_type = "bullion"
        elif any(k in lower for k in ["gold etf", "etf unit", "gold mutual fund"]):
            collateral_type = "gold_etf"
        elif "coin" in lower:
            collateral_type = "coins"
        else:
            collateral_type = "ornaments"
        off_venue = True if any(k in lower for k in ["private sale", "off-venue", "off venue", "private treaty"]) else None
        bullet_trap = True if (
            ("bullet" in lower and any(k in lower for k in ["compound", "rollover", "renewal fee", "balloon"]))
        ) else None

        gold_terms = GoldCollateralTerms(
            gross_weight_grams=gross_w,
            stone_deduction_grams=stone_w,
            net_weight_grams=net_w,
            purity_karat=purity if purity and 14 <= purity <= 24 else None,
            assessed_value_inr=assessed,
            stated_ltv_pct=ltv,
            margin_call_trigger_pct=margin_call,
            auction_notice_days=notice_days,
            auction_reserve_floor_pct=reserve_pct,
            surplus_refund_days=surplus_days,
            stone_deduction_itemized=stone_itemized,
            collateral_type=collateral_type,
            off_venue_private_sale=off_venue,
            bullet_compounding_or_renewal_trap=bullet_trap,
        )

    clauses: list[ExtractedClause] = []
    for idx, line in enumerate(redacted_text.splitlines(), start=1):
        clean = line.strip()
        if len(clean) < 25:
            continue
        low_line = clean.lower()
        if any(kw in low_line for kw in ["auction", "penal", "foreclosure", "margin call", "surplus", "consent", "kfs"]):
            risk = "high" if any(h in low_line for h in ["without notice", "forfeit", "compound", "85%", "75%", "hidden"]) else "medium"
            clauses.append(
                ExtractedClause(
                    clause_id=f"CL-{idx}",
                    category="risk_clause",
                    original_text=clean[:400],
                    risk_level=risk,
                )
            )
            if len(clauses) >= 6:
                break

    return StandardizedLoanData(
        loan_type=loan_type,
        has_kfs=has_kfs,
        kfs_cooling_off_days=cooling_days,
        sanctioned_amount_inr=sanctioned,
        stated_interest_rate_pct=stated_rate,
        factor_rate=factor_rate,
        rate_type=rate_type,
        repayment_frequency=freq,
        tenure_periods=tenure_periods,
        stated_installment_inr=stated_installment,
        fees=fees,
        penal_interest_compounded=penal_compounded,
        foreclosure_charge_pct=foreclosure_pct,
        gold_collateral=gold_terms,
        clauses=clauses,
        redacted_source_text=redacted_text,
        pii_redaction_count=pii_redaction_count,
    )


def _extract_via_openai_compatible(redacted_text: str) -> Optional[StandardizedLoanData]:
    settings = get_settings()
    if not settings.llm_api_key or not settings.llm_base_url or not settings.llm_model:
        return None
    schema_hint = json.dumps(StandardizedLoanData.model_json_schema())
    prompt = (
        "Extract Indian loan contract terms from the PII-redacted text below into valid JSON "
        "matching this Pydantic schema. Return ONLY JSON.\nSchema:\n"
        f"{schema_hint[:3000]}\n\nContract Text:\n{redacted_text[:6000]}"
    )
    try:
        resp = httpx.post(
            f"{settings.llm_base_url.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {settings.llm_api_key}"},
            json={
                "model": settings.llm_model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.0,
            },
            timeout=25.0,
        )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
        json_match = re.search(r"\{.*\}", content, flags=re.DOTALL)
        if not json_match:
            return None
        parsed = StandardizedLoanData.model_validate_json(json_match.group(0))
        parsed.redacted_source_text = redacted_text
        return parsed
    except Exception:
        return None


def extract_standardized_loan(
    redacted_text: str,
    loan_type_hint: Optional[LoanType] = None,
    pii_redaction_count: int = 0,
) -> StandardizedLoanData:
    """Route extraction to configured LLM/LoRA backend with safe deterministic fallback."""
    settings = get_settings()
    if settings.llm_mode == "openai_compatible":
        remote = _extract_via_openai_compatible(redacted_text)
        if remote is not None:
            remote.pii_redaction_count = pii_redaction_count
            return remote

    return extract_loan_data_heuristic(
        redacted_text=redacted_text,
        loan_type_hint=loan_type_hint,
        pii_redaction_count=pii_redaction_count,
    )
