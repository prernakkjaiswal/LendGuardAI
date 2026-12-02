"""Generate 240 anonymized Indian retail/MSME loan training & evaluation samples."""

import json
import random
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
OUTPUT_PATH = ROOT_DIR / "data" / "synthetic_loans_240.jsonl"


def _make_gold_loan(idx: int, rng: random.Random) -> dict:
    sanctioned = rng.choice([75000, 150000, 280000, 420000, 650000])
    ltv = rng.choice([72.0, 79.0, 84.5, 86.5, 88.0])
    assessed = round(sanctioned / (ltv / 100.0), 2)
    gross_w = round(assessed / 6800.0, 2)
    stone_w = round(rng.uniform(0.5, 3.5), 2)
    notice_days = rng.choice([5, 7, 14, 21, 30])
    reserve_pct = rng.choice([80.0, 85.0, 90.0, 92.0])
    refund_days = rng.choice([5, 7, 15, 30])
    has_kfs = rng.choice([True, False])
    unlisted_fee = rng.choice([0, 1500, 3500])
    rate = rng.choice([10.5, 14.0, 18.0, 22.0])

    text = (
        f"Gold Loan Pledge Receipt #{idx}\n"
        f"{'Key Facts Statement (KFS) attached.' if has_kfs else 'No KFS provided.'}\n"
        f"Sanctioned Amount: Rs {sanctioned}\n"
        f"Interest Rate: {rate}% bullet\n"
        f"Tenure: 6 months\n"
        f"Gross weight: {gross_w}g, Stone deduction: {stone_w}g, 22K gold\n"
        f"Assessed Value: Rs {assessed}\n"
        f"LTV: {ltv}%\n"
        f"Auction notice period: {notice_days} days\n"
        f"Reserve price: {reserve_pct}%\n"
        f"Surplus refund within {refund_days} days\n"
        + (f"Valuation Fee: Rs {unlisted_fee} (not in KFS)\n" if unlisted_fee else "")
    )

    cap = 85.0 if sanctioned <= 250_000 else (80.0 if sanctioned <= 500_000 else 75.0)
    risk_flags = []
    if not has_kfs:
        risk_flags.append("KFS_MISSING")
    if unlisted_fee > 0:
        risk_flags.append("KFS_UNLISTED_FEES")
    if ltv > cap:
        risk_flags.append("GOLD_LTV_BREACH")
    if notice_days < 14:
        risk_flags.append("GOLD_SHORT_AUCTION_NOTICE")
    if reserve_pct < 90.0:
        risk_flags.append("GOLD_RESERVE_PRICE_VIOLATION")
    if refund_days > 7:
        risk_flags.append("GOLD_SURPLUS_REFUND_DELAY")

    return {
        "id": f"SYN-GOLD-{idx:03d}",
        "loan_type": "gold_loan",
        "contract_text": text,
        "labels": {
            "sanctioned_amount_inr": sanctioned,
            "has_kfs": has_kfs,
            "stated_interest_rate_pct": rate,
            "ltv_pct": ltv,
            "risk_flags": risk_flags,
        },
    }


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

    risk_flags = ["HIGH_COST_CREDIT"]
    if not has_kfs:
        risk_flags.extend(["KFS_MISSING", "KFS_UNLISTED_FEES"])

    return {
        "id": f"SYN-MSME-{idx:03d}",
        "loan_type": "msme_frequent",
        "contract_text": text,
        "labels": {
            "sanctioned_amount_inr": sanctioned,
            "has_kfs": has_kfs,
            "factor_rate": factor,
            "repayment_frequency": freq,
            "tenure_periods": periods,
            "risk_flags": risk_flags,
        },
    }


def _make_lap_or_vehicle_loan(idx: int, rng: random.Random, loan_type: str) -> dict:
    sanctioned = rng.choice([400000, 850000, 1500000] if loan_type == "lap" else [90000, 350000, 750000])
    rate = rng.choice([11.5, 14.5, 17.5])
    rate_type = rng.choice(["reducing", "flat"])
    months = rng.choice([24, 36, 48, 60])
    foreclosure = rng.choice([0.0, 2.0, 5.5])
    penal_compounded = rng.choice([False, True])
    has_kfs = rng.choice([True, False])

    title = "Loan Against Property" if loan_type == "lap" else "Vehicle Hypothecation Loan"
    text = (
        f"{title} Agreement #{idx}\n"
        f"{'Key Facts Statement (KFS) enclosed.' if has_kfs else 'No KFS provided.'}\n"
        f"Sanctioned Amount: Rs {sanctioned}\n"
        f"Interest Rate: {rate}% {rate_type}\n"
        f"Tenure: {months} months\n"
        f"Foreclosure charge: {foreclosure}%\n"
        + ("Overdue penal charges will be compounded monthly.\n" if penal_compounded else "")
    )

    risk_flags = []
    if not has_kfs:
        risk_flags.append("KFS_MISSING")
    if foreclosure > 4.0:
        risk_flags.append("STEEP_FORECLOSURE_PENALTY")
    if penal_compounded:
        risk_flags.append("RBI_PENAL_CAPITALIZATION")

    return {
        "id": f"SYN-{loan_type.upper()}-{idx:03d}",
        "loan_type": loan_type,
        "contract_text": text,
        "labels": {
            "sanctioned_amount_inr": sanctioned,
            "has_kfs": has_kfs,
            "stated_interest_rate_pct": rate,
            "rate_type": rate_type,
            "tenure_periods": months,
            "risk_flags": risk_flags,
        },
    }


def generate_dataset(count_per_category: int = 60, seed: int = 42) -> list[dict]:
    rng = random.Random(seed)
    rows: list[dict] = []
    for i in range(1, count_per_category + 1):
        rows.append(_make_gold_loan(i, rng))
        rows.append(_make_msme_loan(i, rng))
        rows.append(_make_lap_or_vehicle_loan(i, rng, "lap"))
        rows.append(_make_lap_or_vehicle_loan(i, rng, "vehicle_loan"))
    return rows


def main() -> None:
    rows = generate_dataset(count_per_category=60, seed=42)
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_PATH.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"Generated {len(rows)} synthetic loan samples at {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
