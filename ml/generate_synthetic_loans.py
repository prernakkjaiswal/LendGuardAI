"""Generate anonymized Indian retail, Gold, MSME, LAP, and Vehicle loan datasets.

Covers all 8 RBI Gold Loan red-flag terminologies, RBI KFS disclosures,
deterministic cost-to-be-paid calculations, clause-level annotations,
and side-by-side loan comparison pairs for Colab training & evaluation.
"""

import json
import random
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.services.audit_pipeline import run_audit_from_text  # noqa: E402

OUTPUT_PATH = ROOT_DIR / "data" / "synthetic_loans_240.jsonl"
COMPARISONS_PATH = ROOT_DIR / "data" / "synthetic_comparisons.jsonl"


def _make_gold_loan(idx: int, rng: random.Random) -> dict:
    sanctioned = rng.choice([75000, 150000, 280000, 420000, 650000])
    ltv = rng.choice([72.0, 79.0, 84.5, 86.5, 88.0])
    assessed = round(sanctioned / (ltv / 100.0), 2)
    gold_rate_22k = rng.choice([6800.0, 7250.0, 7680.0])

    # Collateral type & weight cap violations (1 kg ornaments, 50g coins, banned bullion/ETF)
    collateral_variant = rng.choice(
        ["ornaments", "ornaments", "ornaments", "coins_ok", "coins_over", "bullion", "gold_etf"]
    )
    if collateral_variant == "coins_ok":
        gross_w = round(rng.uniform(20.0, 48.0), 2)
        collateral_line = "Collateral type: Bank-minted gold coins"
    elif collateral_variant == "coins_over":
        gross_w = round(rng.uniform(60.0, 95.0), 2)
        collateral_line = "Collateral type: Gold coins (exceeds 50g RBI cap)"
    elif collateral_variant == "bullion":
        gross_w = round(assessed / gold_rate_22k, 2)
        collateral_line = "Collateral type: Primary bullion gold bar"
    elif collateral_variant == "gold_etf":
        gross_w = round(assessed / gold_rate_22k, 2)
        collateral_line = "Collateral type: Gold ETF units"
    else:
        gross_w = round(assessed / gold_rate_22k, 2)
        if idx % 19 == 0:
            gross_w = 1120.0  # > 1 kg ornament cap
        collateral_line = "Collateral type: Gold ornaments"

    stone_itemized = rng.choice([True, True, False])
    stone_w = round(rng.uniform(0.5, 3.5), 2)
    notice_days = rng.choice([5, 7, 14, 21, 30])
    reserve_pct = rng.choice([80.0, 85.0, 90.0, 92.0])
    off_venue = rng.choice([False, False, False, True])
    refund_days = rng.choice([5, 7, 15, 30])
    has_kfs = rng.choice([True, False])
    unlisted_fee = rng.choice([0, 1500, 3500])
    proc_fee = rng.choice([0, 750, 1800])
    rate = rng.choice([10.5, 14.0, 18.0, 22.0])
    months = rng.choice([6, 12])
    bullet_trap = rng.choice([False, False, True])
    margin_call_trigger = rng.choice([85.0, 88.0, 92.0])

    weight_line = (
        f"Gross weight: {gross_w}g, Stone deduction: {stone_w}g, 22K gold"
        if stone_itemized
        else f"Gross weight: {gross_w}g, 22K gold (stone deduction not itemized)"
    )

    lines = [
        f"Gold Loan Pledge Receipt #{idx}",
        "Key Facts Statement (KFS) attached." if has_kfs else "No KFS provided.",
        f"Sanctioned Amount: Rs {sanctioned}",
        f"Interest Rate: {rate}% bullet",
        f"Tenure: {months} months",
        collateral_line,
        weight_line,
        f"Assessed Value: Rs {assessed}",
        f"LTV: {ltv}%",
        f"Margin call trigger: {margin_call_trigger}%",
        f"Auction notice period: {notice_days} days",
        f"Reserve price: {reserve_pct}%",
        f"Surplus refund within {refund_days} days",
    ]
    if proc_fee:
        lines.append(f"Processing Fee: Rs {proc_fee}")
    if unlisted_fee:
        lines.append(f"Valuation Fee: Rs {unlisted_fee} (not in KFS)")
    if off_venue:
        lines.append("Auction clause: Lender may execute private sale off-venue without public bidding.")
    if bullet_trap:
        lines.append("Bullet repayment compounds interest at maturity with hidden renewal fee.")

    text = "\n".join(lines) + "\n"
    audit = run_audit_from_text(text)

    return _build_sample_record(
        sample_id=f"SYN-GOLD-{idx:03d}",
        loan_type="gold_loan",
        contract_text=text,
        audit=audit,
        extra_labels={
            "ltv_pct": ltv,
            "gold_rate_22k_inr_per_g": gold_rate_22k,
            "stressed_ltv_10pct_drop": round(ltv / 0.90, 2),
            "stressed_ltv_15pct_drop": round(ltv / 0.85, 2),
            "margin_call_triggered_at_15pct_drop": round(ltv / 0.85, 2) >= margin_call_trigger,
        },
    )


def _make_msme_loan(idx: int, rng: random.Random) -> dict:
    sanctioned = rng.choice([100000, 200000, 350000, 500000])
    factor = rng.choice([1.15, 1.22, 1.28, 1.35])
    freq = rng.choice(["daily", "weekly"])
    periods = 100 if freq == "daily" else 26
    installment = round((sanctioned * factor) / periods, 2)
    proc_fee = rng.choice([4000, 8000, 15000])
    has_kfs = rng.choice([True, False])

    text = (
        f"MSME Working Capital Agreement #{idx}\n"
        f"{'Key Facts Statement provided.' if has_kfs else 'KFS not provided.'}\n"
        f"Sanctioned Amount: Rs {sanctioned}\n"
        f"Factor Rate: {factor}\n"
        f"{freq.capitalize()} debit: Rs {installment}\n"
        f"Tenure: {periods} {'days' if freq == 'daily' else 'weeks'}\n"
        f"Processing Fee: Rs {proc_fee} {'(disclosed in KFS)' if has_kfs else '(not in KFS)'}\n"
    )
    audit = run_audit_from_text(text)

    return _build_sample_record(
        sample_id=f"SYN-MSME-{idx:03d}",
        loan_type="msme_frequent",
        contract_text=text,
        audit=audit,
        extra_labels={"factor_rate": factor},
    )


def _make_lap_or_vehicle_loan(idx: int, rng: random.Random, loan_type: str) -> dict:
    sanctioned = rng.choice([400000, 850000, 1500000] if loan_type == "lap" else [90000, 350000, 750000])
    rate = rng.choice([11.5, 14.5, 17.5])
    rate_type = rng.choice(["reducing", "flat"])
    months = rng.choice([24, 36, 48, 60])
    foreclosure = rng.choice([0.0, 2.0, 5.5])
    proc_fee = rng.choice([0, 3500, 7500])
    penal_compounded = rng.choice([False, True])
    has_kfs = rng.choice([True, False])

    title = "Loan Against Property" if loan_type == "lap" else "Vehicle Hypothecation Loan"
    text = (
        f"{title} Agreement #{idx}\n"
        f"{'Key Facts Statement (KFS) enclosed.' if has_kfs else 'No KFS provided.'}\n"
        f"Sanctioned Amount: Rs {sanctioned}\n"
        f"Interest Rate: {rate}% {rate_type}\n"
        f"Tenure: {months} months\n"
        + (f"Processing Fee: Rs {proc_fee}\n" if proc_fee else "")
        + f"Foreclosure charge: {foreclosure}%\n"
        + ("Overdue penal charges will be compounded monthly.\n" if penal_compounded else "")
    )
    audit = run_audit_from_text(text)

    return _build_sample_record(
        sample_id=f"SYN-{loan_type.upper()}-{idx:03d}",
        loan_type=loan_type,
        contract_text=text,
        audit=audit,
        extra_labels={},
    )


def _build_sample_record(
    sample_id: str,
    loan_type: str,
    contract_text: str,
    audit,
    extra_labels: dict,
) -> dict:
    ld = audit.loan_data
    fb = audit.financial_breakdown
    red_flags_detail = [
        {
            "code": rf.code,
            "title": rf.title,
            "severity": rf.severity.value,
            "explanation": rf.explanation,
            "plain_action": rf.plain_action,
            "citations": [c.circular_id for c in rf.citations],
        }
        for rf in audit.red_flags
    ]
    clause_findings = [
        {
            "clause_id": cl.clause_id,
            "text": cl.original_text,
            "risk_level": cl.risk_level,
        }
        for cl in ld.clauses
    ]
    alternatives = [
        {
            "scheme_name": alt.scheme_name,
            "provider": alt.provider,
            "indicative_rate_range_pct": alt.indicative_rate_range_pct,
            "why_better": alt.why_better,
            "estimated_savings_inr": alt.estimated_savings_inr,
        }
        for alt in audit.alternative_schemes
    ]

    labels = {
        "sanctioned_amount_inr": ld.sanctioned_amount_inr,
        "has_kfs": ld.has_kfs,
        "stated_interest_rate_pct": ld.stated_interest_rate_pct,
        "rate_type": ld.rate_type.value,
        "repayment_frequency": ld.repayment_frequency.value,
        "tenure_periods": ld.tenure_periods,
        "risk_flags": [rf.code for rf in audit.red_flags],
        "risk_score": audit.risk_score,
        "risk_tier": audit.risk_tier,
        "cost_breakdown": {
            "sanctioned_amount_inr": fb.sanctioned_amount_inr,
            "total_upfront_deductions_inr": fb.total_upfront_deductions_inr,
            "net_disbursed_cash_inr": fb.net_disbursed_cash_inr,
            "installment_amount_inr": fb.installment_amount_inr,
            "total_interest_inr": fb.total_interest_inr,
            "total_fees_and_charges_inr": fb.total_fees_and_charges_inr,
            "total_amount_payable_inr": fb.total_amount_payable_inr,
            "true_nominal_apr_pct": fb.true_nominal_apr_pct,
            "true_effective_apr_pct": fb.true_effective_apr_pct,
            "cost_of_credit_pct": fb.cost_of_credit_pct,
        },
        "summary_bullets": audit.plain_summary_bullets,
        "red_flags_detail": red_flags_detail,
        "clause_findings": clause_findings,
        "alternative_schemes": alternatives,
        **extra_labels,
    }
    return {
        "id": sample_id,
        "loan_type": loan_type,
        "contract_text": contract_text,
        "labels": labels,
    }


def generate_comparison_pairs(rows: list[dict], seed: int = 42) -> list[dict]:
    """Create side-by-side loan comparison pairs showing advantages & savings."""
    rng = random.Random(seed)
    by_type: dict[str, list[dict]] = {}
    for r in rows:
        by_type.setdefault(r["loan_type"], []).append(r)

    pairs: list[dict] = []
    pair_idx = 1
    for loan_type, group in by_type.items():
        shuffled = group[:]
        rng.shuffle(shuffled)
        for i in range(0, len(shuffled) - 1, 2):
            a = shuffled[i]
            b = shuffled[i + 1]
            cost_a = a["labels"]["cost_breakdown"]
            cost_b = b["labels"]["cost_breakdown"]
            score_a = a["labels"]["risk_score"]
            score_b = b["labels"]["risk_score"]

            apr_a = cost_a["true_effective_apr_pct"]
            apr_b = cost_b["true_effective_apr_pct"]
            pay_a = cost_a["total_amount_payable_inr"]
            pay_b = cost_b["total_amount_payable_inr"]

            # Composite winner balancing lower True APR and lower RBI compliance risk
            penalty_a = apr_a + score_a * 0.4
            penalty_b = apr_b + score_b * 0.4
            recommended = "Offer A" if penalty_a <= penalty_b else "Offer B"
            savings_inr = round(abs(pay_a - pay_b), 2)

            adv_a = []
            adv_b = []
            if apr_a < apr_b:
                adv_a.append(f"Lower True Effective APR ({apr_a:.2f}% vs {apr_b:.2f}%)")
            elif apr_b < apr_a:
                adv_b.append(f"Lower True Effective APR ({apr_b:.2f}% vs {apr_a:.2f}%)")
            if cost_a["total_upfront_deductions_inr"] < cost_b["total_upfront_deductions_inr"]:
                adv_a.append(
                    f"Lower upfront deductions (Rs {cost_a['total_upfront_deductions_inr']:,.0f} vs Rs {cost_b['total_upfront_deductions_inr']:,.0f})"
                )
            elif cost_b["total_upfront_deductions_inr"] < cost_a["total_upfront_deductions_inr"]:
                adv_b.append(
                    f"Lower upfront deductions (Rs {cost_b['total_upfront_deductions_inr']:,.0f} vs Rs {cost_a['total_upfront_deductions_inr']:,.0f})"
                )
            if score_a < score_b:
                adv_a.append(
                    f"Fewer RBI compliance risks (Risk Score {score_a} vs {score_b}; {len(a['labels']['risk_flags'])} vs {len(b['labels']['risk_flags'])} flags)"
                )
            elif score_b < score_a:
                adv_b.append(
                    f"Fewer RBI compliance risks (Risk Score {score_b} vs {score_a}; {len(b['labels']['risk_flags'])} vs {len(a['labels']['risk_flags'])} flags)"
                )
            if a["labels"]["has_kfs"] and not b["labels"]["has_kfs"]:
                adv_a.append("Provides mandatory RBI Key Facts Statement (KFS)")
            elif b["labels"]["has_kfs"] and not a["labels"]["has_kfs"]:
                adv_b.append("Provides mandatory RBI Key Facts Statement (KFS)")

            pairs.append(
                {
                    "pair_id": f"CMP-{pair_idx:03d}",
                    "loan_type": loan_type,
                    "offer_a": a["contract_text"],
                    "offer_b": b["contract_text"],
                    "comparison": {
                        "recommended_offer": recommended,
                        "offer_a_true_apr_pct": apr_a,
                        "offer_b_true_apr_pct": apr_b,
                        "offer_a_total_payable_inr": pay_a,
                        "offer_b_total_payable_inr": pay_b,
                        "offer_a_risk_score": score_a,
                        "offer_b_risk_score": score_b,
                        "estimated_total_difference_inr": savings_inr,
                        "advantages_offer_a": adv_a or ["Comparable pricing structure"],
                        "advantages_offer_b": adv_b or ["Comparable pricing structure"],
                    },
                }
            )
            pair_idx += 1
    return pairs


def generate_dataset(count_per_category: int = 80, seed: int = 42) -> list[dict]:
    rng = random.Random(seed)
    rows: list[dict] = []
    for i in range(1, count_per_category + 1):
        rows.append(_make_gold_loan(i, rng))
        rows.append(_make_msme_loan(i, rng))
        rows.append(_make_lap_or_vehicle_loan(i, rng, "lap"))
        rows.append(_make_lap_or_vehicle_loan(i, rng, "vehicle_loan"))
    return rows


def main() -> None:
    rows = generate_dataset(count_per_category=80, seed=42)
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_PATH.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    pairs = generate_comparison_pairs(rows, seed=42)
    with COMPARISONS_PATH.open("w", encoding="utf-8") as f:
        for pair in pairs:
            f.write(json.dumps(pair, ensure_ascii=False) + "\n")

    print(f"Generated {len(rows)} synthetic loan samples at {OUTPUT_PATH}")
    print(f"Generated {len(pairs)} loan comparison pairs at {COMPARISONS_PATH}")


if __name__ == "__main__":
    main()
