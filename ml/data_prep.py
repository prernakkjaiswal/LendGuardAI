"""Unified dataset normalization pipeline for LendGuard AI LoRA fine-tuning.

Combines:
- CUAD & LEDGAR clause classification corpora
- Indian legal sources (KanoonGPT/indian-legal-documents, d-riti, ILDC)
- RBI KFS & Gold Collateral circulars
- 240 synthetic Indian loan contracts (Gold, LAP, Vehicle, MSME daily/weekly)
"""

import json
from pathlib import Path
from typing import Iterable


ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data"
OUT_PATH = ROOT_DIR / "ml" / "outputs" / "unified_train.jsonl"


def format_instruction_record(
    source_name: str,
    input_text: str,
    target_json: dict,
) -> dict:
    prompt = (
        "You are LendGuard AI. Extract StandardizedLoanData fields and RBI risk flags "
        "from the following PII-redacted Indian loan/legal text as valid JSON.\n\n"
        f"Source: {source_name}\nText:\n{input_text[:3000]}\n\nJSON:"
    )
    return {
        "source": source_name,
        "prompt": prompt,
        "completion": json.dumps(target_json, ensure_ascii=False),
    }


def load_synthetic_records() -> Iterable[dict]:
    syn_path = DATA_DIR / "synthetic_loans_240.jsonl"
    if not syn_path.exists():
        return []
    records = []
    with syn_path.open("r", encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            records.append(
                format_instruction_record(
                    source_name=f"synthetic:{row['loan_type']}",
                    input_text=row["contract_text"],
                    target_json=row["labels"],
                )
            )
    return records


def load_rbi_circular_records() -> Iterable[dict]:
    rbi_path = DATA_DIR / "rbi_circulars" / "rbi_rules_corpus.json"
    if not rbi_path.exists():
        return []
    docs = json.loads(rbi_path.read_text(encoding="utf-8"))
    return [
        format_instruction_record(
            source_name="rbi_circular",
            input_text=f"{d['title']} - {d['section']}: {d['excerpt']}",
            target_json={
                "circular_id": d["circular_id"],
                "topic": d["topic"],
                "tags": d["tags"],
            },
        )
        for d in docs
    ]


def load_huggingface_corpora(max_per_dataset: int = 500) -> list[dict]:
    """Optional Hugging Face loader for CUAD, LEDGAR, KanoonGPT, d-riti, and ILDC."""
    try:
        from datasets import load_dataset
    except ImportError:
        return []

    specs = [
        ("lex_glue", "ledgar", "text", "label"),
        ("theatticusproject/cuad-qa", None, "context", "question"),
        ("KanoonGPT/indian-legal-documents", None, "text", "title"),
        ("d-riti/Dataset-For-Indian-legal-knowledge-base", None, "text", "label"),
        ("ildc", None, "text", "label"),
    ]
    collected: list[dict] = []
    for ds_name, config, text_col, label_col in specs:
        try:
            ds = load_dataset(ds_name, config, split=f"train[:{max_per_dataset}]")
            for item in ds:
                text_val = str(item.get(text_col, ""))[:2000]
                label_val = item.get(label_col, "legal_clause")
                if text_val:
                    collected.append(
                        format_instruction_record(
                            source_name=ds_name,
                            input_text=text_val,
                            target_json={"clause_label": str(label_val)},
                        )
                    )
        except Exception:
            continue
    return collected


def build_unified_corpus(include_hf: bool = False) -> Path:
    all_records = list(load_synthetic_records()) + list(load_rbi_circular_records())
    if include_hf:
        all_records.extend(load_huggingface_corpora())

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUT_PATH.open("w", encoding="utf-8") as f:
        for rec in all_records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"Saved {len(all_records)} unified training records to {OUT_PATH}")
    return OUT_PATH


if __name__ == "__main__":
    build_unified_corpus(include_hf=False)
