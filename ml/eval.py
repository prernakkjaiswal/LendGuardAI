"""Evaluate extraction, cost calculation, & RBI compliance flag accuracy."""

import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.services.audit_pipeline import run_audit_from_text  # noqa: E402


def evaluate_baseline(dataset_path: Path) -> dict:
    if not dataset_path.exists():
        raise FileNotFoundError(f"Missing dataset: {dataset_path}")

    total = 0
    sanctioned_exact = 0
    payable_exact = 0
    flag_tp = 0
    flag_fp = 0
    flag_fn = 0

    with dataset_path.open("r", encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            total += 1
            res = run_audit_from_text(row["contract_text"])
            lbl = row["labels"]

            if abs(res.loan_data.sanctioned_amount_inr - lbl["sanctioned_amount_inr"]) < 1.0:
                sanctioned_exact += 1

            expected_payable = lbl.get("cost_breakdown", {}).get("total_amount_payable_inr")
            if expected_payable is not None:
                if abs(res.financial_breakdown.total_amount_payable_inr - expected_payable) < 1.0:
                    payable_exact += 1

            pred_flags = {rf.code for rf in res.red_flags}
            true_flags = set(lbl["risk_flags"])
            flag_tp += len(pred_flags & true_flags)
            flag_fp += len(pred_flags - true_flags)
            flag_fn += len(true_flags - pred_flags)

    precision = flag_tp / max(1, flag_tp + flag_fp)
    recall = flag_tp / max(1, flag_tp + flag_fn)
    f1 = (2 * precision * recall) / max(1e-9, precision + recall)

    metrics = {
        "samples_evaluated": total,
        "sanctioned_amount_accuracy": round(sanctioned_exact / max(1, total), 4),
        "total_payable_accuracy": round(payable_exact / max(1, total), 4),
        "risk_flag_precision": round(precision, 4),
        "risk_flag_recall": round(recall, 4),
        "risk_flag_f1": round(f1, 4),
    }
    print(json.dumps(metrics, indent=2))
    return metrics


if __name__ == "__main__":
    evaluate_baseline(ROOT_DIR / "data" / "synthetic_loans_240.jsonl")
