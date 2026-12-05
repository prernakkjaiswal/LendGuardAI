"""Unified multi-dataset preprocessing & EDA pipeline for LendGuard AI.

Integrates all project data sources and produces:
1. Multi-task LLM instruction splits (train.jsonl, val.jsonl, test.jsonl, unified_train.jsonl)
   covering:
   - summarize: Plain-language contract & KFS summarization
   - detect_red_flags: Contract & clause-level RBI red-flag detection (all 8 Gold Loan traps + KFS)
   - compare_offers: Side-by-side loan comparison showing borrower advantages & savings
   - calculate_cost: Complete cost-to-be-paid calculation (fees, interest, True APR, LTV stress)
2. Tabular/NLP feature matrix (tabular_contracts.csv) for fast scikit-learn baselines & EDA
3. Historical gold price drawdown stress profile (gold_stress_profile.json)
4. Data quality & EDA summary (eda_report.json)
"""

import argparse
import csv
import json
import math
import random
import re
from collections import Counter
from pathlib import Path
from typing import Any, Optional

import numpy as np

try:
    import pandas as pd
except ImportError:
    pd = None  # Fallback to stdlib csv + numpy when running minimal backend venv


ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data"
OUTPUT_DIR = ROOT_DIR / "ml" / "outputs"
OUT_PATH = OUTPUT_DIR / "unified_train.jsonl"

TASK_INSTRUCTIONS = {
    "summarize": (
        "You are LendGuard AI. Summarize the following Indian loan or legal document in plain, "
        "jargon-free language for a borrower, highlighting money in hand, repayment obligations, "
        "collateral terms, and key warnings as valid JSON."
    ),
    "detect_red_flags": (
        "You are LendGuard AI. Audit the following PII-redacted Indian loan contract or clause "
        "against RBI KFS and Gold/Silver Collateral Master Directions. Identify contract-level and "
        "clause-level red flags, risk score, severity, and RBI citations as valid JSON."
    ),
    "compare_offers": (
        "You are LendGuard AI. Compare the two Indian loan offers (or offer vs RBI/PMMY benchmark) "
        "below. Compute cost differences, highlight advantages of each offer, and recommend the "
        "better option for the borrower as valid JSON."
    ),
    "calculate_cost": (
        "You are LendGuard AI. Calculate the complete cost to be paid by the borrower including "
        "sanctioned principal, all upfront/hidden/penal/end fees, net cash in hand, total interest, "
        "total amount payable, True Nominal & Effective APR, and gold LTV stress impact as valid JSON."
    ),
}


def clean_legal_text(text: str) -> str:
    """Normalize whitespace, strip control characters, and collapse boilerplate spacing."""
    if not text:
        return ""
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", str(text))
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def format_instruction_record(
    source_name: str,
    task: str,
    input_text: str,
    target_json: dict | list,
) -> dict:
    instruction = TASK_INSTRUCTIONS.get(task, TASK_INSTRUCTIONS["detect_red_flags"])
    clean_input = clean_legal_text(input_text)[:3500]
    prompt = (
        f"{instruction}\n\n"
        f"Task: {task}\n"
        f"Source: {source_name}\n"
        f"Input:\n{clean_input}\n\n"
        "JSON:"
    )
    return {
        "source": source_name,
        "task": task,
        "prompt": prompt,
        "completion": json.dumps(target_json, ensure_ascii=False),
    }


# ---------------------------------------------------------------------------
# 1. Synthetic Multi-Task Loans & Comparison Pairs
# ---------------------------------------------------------------------------
def load_synthetic_multitask_records() -> tuple[list[dict], list[dict]]:
    """Build all 4 training tasks + tabular feature rows from synthetic loans & comparisons."""
    syn_path = DATA_DIR / "synthetic_loans_240.jsonl"
    cmp_path = DATA_DIR / "synthetic_comparisons.jsonl"
    records: list[dict] = []
    tabular_rows: list[dict] = []

    if syn_path.exists():
        with syn_path.open("r", encoding="utf-8") as f:
            for line in f:
                row = json.loads(line)
                lbl = row["labels"]
                text = row["contract_text"]
                src = f"synthetic:{row['loan_type']}"

                # Task 1: Summarization
                records.append(
                    format_instruction_record(
                        source_name=src,
                        task="summarize",
                        input_text=text,
                        target_json={
                            "loan_type": row["loan_type"],
                            "risk_tier": lbl["risk_tier"],
                            "summary_bullets": lbl["summary_bullets"],
                            "alternative_schemes": lbl.get("alternative_schemes", []),
                        },
                    )
                )

                # Task 2: Red Flag Detection (contract + clause level)
                records.append(
                    format_instruction_record(
                        source_name=src,
                        task="detect_red_flags",
                        input_text=text,
                        target_json={
                            "risk_flags": lbl["risk_flags"],
                            "risk_score": lbl["risk_score"],
                            "risk_tier": lbl["risk_tier"],
                            "red_flags_detail": lbl["red_flags_detail"],
                            "clause_findings": lbl["clause_findings"],
                        },
                    )
                )

                # Task 4: Cost-to-be-Paid Calculation (+ Gold LTV stress if applicable)
                cost_target = dict(lbl["cost_breakdown"])
                if "ltv_pct" in lbl:
                    cost_target["ltv_stress_test"] = {
                        "current_ltv_pct": lbl["ltv_pct"],
                        "stressed_ltv_10pct_drop": lbl["stressed_ltv_10pct_drop"],
                        "stressed_ltv_15pct_drop": lbl["stressed_ltv_15pct_drop"],
                        "margin_call_triggered_at_15pct_drop": lbl[
                            "margin_call_triggered_at_15pct_drop"
                        ],
                    }
                records.append(
                    format_instruction_record(
                        source_name=src,
                        task="calculate_cost",
                        input_text=text,
                        target_json=cost_target,
                    )
                )

                # Task 3 (single offer vs formal alternative benchmark)
                if lbl.get("alternative_schemes"):
                    best_alt = lbl["alternative_schemes"][0]
                    records.append(
                        format_instruction_record(
                            source_name=src,
                            task="compare_offers",
                            input_text=(
                                f"Proposed Offer:\n{text}\n\n"
                                f"Formal Benchmark Alternative:\n{best_alt['scheme_name']} "
                                f"({best_alt['provider']}) at {best_alt['indicative_rate_range_pct']}"
                            ),
                            target_json={
                                "recommended_offer": best_alt["scheme_name"],
                                "proposed_true_apr_pct": lbl["cost_breakdown"][
                                    "true_effective_apr_pct"
                                ],
                                "proposed_total_payable_inr": lbl["cost_breakdown"][
                                    "total_amount_payable_inr"
                                ],
                                "estimated_savings_inr": best_alt["estimated_savings_inr"],
                                "advantages_alternative": [
                                    best_alt["why_better"],
                                    f"Estimated savings of Rs {best_alt['estimated_savings_inr']:,.2f}",
                                ],
                                "disadvantages_proposed": lbl["risk_flags"],
                            },
                        )
                    )

                cb = lbl["cost_breakdown"]
                tabular_rows.append(
                    {
                        "id": row["id"],
                        "loan_type": row["loan_type"],
                        "contract_text": clean_legal_text(text),
                        "sanctioned_amount_inr": cb["sanctioned_amount_inr"],
                        "upfront_deductions_inr": cb["total_upfront_deductions_inr"],
                        "net_disbursed_inr": cb["net_disbursed_cash_inr"],
                        "total_interest_inr": cb["total_interest_inr"],
                        "total_fees_inr": cb["total_fees_and_charges_inr"],
                        "total_payable_inr": cb["total_amount_payable_inr"],
                        "true_effective_apr_pct": cb["true_effective_apr_pct"],
                        "cost_of_credit_pct": cb["cost_of_credit_pct"],
                        "has_kfs": int(bool(lbl.get("has_kfs"))),
                        "risk_score": lbl["risk_score"],
                        "risk_tier": lbl["risk_tier"],
                        "risk_flags": "|".join(lbl["risk_flags"]),
                    }
                )

    # Task 3: Side-by-side Offer A vs Offer B comparisons
    if cmp_path.exists():
        with cmp_path.open("r", encoding="utf-8") as f:
            for line in f:
                pair = json.loads(line)
                records.append(
                    format_instruction_record(
                        source_name=f"comparison:{pair['loan_type']}",
                        task="compare_offers",
                        input_text=(
                            f"=== Offer A ===\n{pair['offer_a']}\n\n"
                            f"=== Offer B ===\n{pair['offer_b']}"
                        ),
                        target_json=pair["comparison"],
                    )
                )

    return records, tabular_rows


# ---------------------------------------------------------------------------
# 2. RBI Circulars (Id 12859, Id 12663, Id 13156)
# ---------------------------------------------------------------------------
def load_rbi_circular_records() -> list[dict]:
    rbi_path = DATA_DIR / "rbi_circulars" / "rbi_rules_corpus.json"
    if not rbi_path.exists():
        return []
    docs = json.loads(rbi_path.read_text(encoding="utf-8"))
    records: list[dict] = []
    for d in docs:
        text = f"{d['title']} - {d['section']}\nCircular: {d['circular_id']}\n{d['excerpt']}"
        records.append(
            format_instruction_record(
                source_name="rbi_circular",
                task="summarize",
                input_text=text,
                target_json={
                    "circular_id": d["circular_id"],
                    "topic": d["topic"],
                    "summary": d["excerpt"],
                    "tags": d["tags"],
                },
            )
        )
    return records


# ---------------------------------------------------------------------------
# 3. Kaggle Gold Price Time Series Preprocessing & Collateral Stress Profile
# ---------------------------------------------------------------------------
def _normalize_gold_csv(df: Any, is_per_10g_24k: bool = False) -> Any:
    """Clean a Kaggle gold CSV into standardized columns: date, price_24k_inr_g, price_22k_inr_g."""
    if pd is None:
        return []
    cols_lower = {c.lower().strip(): c for c in df.columns}
    date_col = next((cols_lower[k] for k in cols_lower if "date" in k), None)
    price_col = next(
        (cols_lower[k] for k in cols_lower if k in ("price", "close", "inr", "gold_price") or "price" in k),
        None,
    )
    if not date_col or not price_col:
        return pd.DataFrame(columns=["date", "price_24k_inr_g", "price_22k_inr_g"])

    out = pd.DataFrame()
    out["date"] = pd.to_datetime(df[date_col], dayfirst=True, errors="coerce")
    raw_price = (
        df[price_col]
        .astype(str)
        .str.replace(",", "", regex=False)
        .str.replace("₹", "", regex=False)
        .str.replace("Rs.", "", regex=False)
        .str.strip()
    )
    numeric_price = pd.to_numeric(raw_price, errors="coerce")
    if is_per_10g_24k or (numeric_price.median(skipna=True) > 25000):
        out["price_24k_inr_g"] = numeric_price / 10.0
    else:
        out["price_24k_inr_g"] = numeric_price

    out = out.dropna(subset=["date", "price_24k_inr_g"])
    out = out[out["price_24k_inr_g"] > 500.0]
    out["price_22k_inr_g"] = (out["price_24k_inr_g"] * (22.0 / 24.0)).round(2)
    return out


def build_gold_stress_profile(
    gold_csv_dir: Optional[Path] = None,
    include_kaggle: bool = False,
) -> tuple[dict, list[dict]]:
    """Preprocess 2015-2025 Indian gold prices and generate LTV margin-call stress scenarios."""
    frames: list[Any] = []

    if pd is not None and include_kaggle:
        try:
            import kagglehub

            for slug, per_10g in [
                ("harsh0070/gold-prices-in-india-rupees-per-gram-20212025", False),
                ("nisargchodavadiya/daily-gold-price-20152021-time-series", True),
            ]:
                try:
                    ds_path = Path(kagglehub.dataset_download(slug))
                    for csv_file in ds_path.rglob("*.csv"):
                        frames.append(_normalize_gold_csv(pd.read_csv(csv_file), is_per_10g_24k=per_10g))
                except Exception:
                    continue
        except ImportError:
            pass

    if pd is not None and gold_csv_dir and gold_csv_dir.exists():
        for csv_file in gold_csv_dir.rglob("*.csv"):
            is_10g = "2015" in csv_file.name.lower() or "10g" in csv_file.name.lower()
            frames.append(_normalize_gold_csv(pd.read_csv(csv_file), is_per_10g_24k=is_10g))

    ref_path = DATA_DIR / "gold_prices" / "india_gold_inr.json"
    if pd is not None and frames:
        combined = pd.concat(frames, ignore_index=True)
        combined = combined.sort_values("date").drop_duplicates(subset=["date"]).reset_index(drop=True)
        pct_chg = combined["price_22k_inr_g"].pct_change().abs().fillna(0.0)
        combined = combined[pct_chg <= 0.20].reset_index(drop=True)
        dates = [str(d.date()) for d in combined["date"]]
        prices_22k = combined["price_22k_inr_g"].to_numpy(dtype=float)
        prices_24k = combined["price_24k_inr_g"].to_numpy(dtype=float)
    elif ref_path.exists():
        ref = json.loads(ref_path.read_text(encoding="utf-8"))
        series = sorted(ref.get("series_22k", []), key=lambda x: x["month"])
        dates = [item["month"] + "-01" for item in series]
        prices_22k = np.array([float(item["price_inr"]) for item in series], dtype=float)
        prices_24k = np.round(prices_22k * (24.0 / 22.0), 2)
    else:
        return {"source": "default", "stress_drop_scenarios_pct": [10, 15]}, []

    if len(prices_22k) == 0:
        return {"source": "default", "stress_drop_scenarios_pct": [10, 15]}, []

    rolling_peak = np.maximum.accumulate(prices_22k)
    drawdown_pct = ((prices_22k - rolling_peak) / rolling_peak) * 100.0
    max_drawdown_pct = round(abs(float(np.min(drawdown_pct))), 2)
    p95_drop = round(abs(float(np.percentile(drawdown_pct, 5))), 2)
    latest_22k = round(float(prices_22k[-1]), 2)
    latest_24k = round(float(prices_24k[-1]), 2)

    profile = {
        "rows_cleaned": int(len(prices_22k)),
        "date_start": dates[0],
        "date_end": dates[-1],
        "latest_22k_inr_per_gram": latest_22k,
        "latest_24k_inr_per_gram": latest_24k,
        "historical_max_drawdown_pct": max_drawdown_pct,
        "p95_drawdown_pct": p95_drop,
        "stress_drop_scenarios_pct": sorted({10, 15, max(15, int(round(max_drawdown_pct)))}),
    }

    # Generate gold LTV stress-test training examples anchored to cleaned price series
    stress_records: list[dict] = []
    for ticket, cap in [(180000, 85.0), (360000, 80.0), (650000, 75.0)]:
        net_grams = round((ticket / (cap / 100.0)) / latest_22k, 2)
        assessed = round(net_grams * latest_22k, 2)
        stressed_10 = round((ticket / (assessed * 0.90)) * 100.0, 2)
        stressed_15 = round((ticket / (assessed * 0.85)) * 100.0, 2)
        prompt_text = (
            f"Gold Collateral Stress Check\n"
            f"Sanctioned Amount: Rs {ticket}\n"
            f"Net 22K Gold Weight: {net_grams}g at Rs {latest_22k}/g\n"
            f"Assessed Collateral Value: Rs {assessed}\n"
            f"Current LTV: {cap}%\n"
            f"Simulate 10% and 15% gold price drop impact on RBI LTV cap ({cap}%)."
        )
        stress_records.append(
            format_instruction_record(
                source_name="kaggle_gold_stress",
                task="calculate_cost",
                input_text=prompt_text,
                target_json={
                    "sanctioned_amount_inr": ticket,
                    "assessed_value_inr": assessed,
                    "rbi_ltv_cap_pct": cap,
                    "stressed_ltv_10pct_drop": stressed_10,
                    "stressed_ltv_15pct_drop": stressed_15,
                    "margin_call_risk": stressed_10 > cap,
                    "top_up_cash_needed_at_15pct_drop_inr": round(
                        max(0.0, ticket - (assessed * 0.85 * cap / 100.0)), 2
                    ),
                },
            )
        )
    return profile, stress_records


# ---------------------------------------------------------------------------
# 4. Hugging Face Corpora (d-riti PDFs, KanoonGPT, NPCI banking, LEDGAR, CUAD)
# ---------------------------------------------------------------------------
def _load_d_riti_pdfs(max_files: int = 8, max_chunks: int = 250) -> list[dict]:
    """Download & parse Indian statutory/contract PDFs from d-riti/Dataset-For-Indian-legal-knowledge-base."""
    try:
        from huggingface_hub import HfApi, hf_hub_download
    except ImportError:
        return []

    try:
        import pypdf
    except ImportError:
        pypdf = None

    if pypdf is None:
        return []

    records: list[dict] = []
    try:
        files = HfApi().list_repo_files(
            "d-riti/Dataset-For-Indian-legal-knowledge-base", repo_type="dataset"
        )
        pdf_files = [
            f
            for f in files
            if f.lower().endswith(".pdf") and "hin" not in f.lower() and "hindi" not in f.lower()
        ][:max_files]

        for fname in pdf_files:
            local_pdf = hf_hub_download(
                repo_id="d-riti/Dataset-For-Indian-legal-knowledge-base",
                filename=fname,
                repo_type="dataset",
            )
            reader = pypdf.PdfReader(local_pdf)
            full_text = "\n".join((page.extract_text() or "") for page in reader.pages[:40])
            clean = clean_legal_text(full_text)
            if not clean:
                continue
            # Split into ~1200-char clause/statute chunks
            for i in range(0, min(len(clean), 1200 * 40), 1200):
                chunk = clean[i : i + 1200].strip()
                if len(chunk) < 200:
                    continue
                is_contract_act = "contract" in fname.lower() or "pledge" in chunk.lower()
                records.append(
                    format_instruction_record(
                        source_name=f"d-riti:{Path(fname).name}",
                        task="summarize",
                        input_text=chunk,
                        target_json={
                            "document": Path(fname).name,
                            "domain": "Indian Contract / Commercial Law"
                            if is_contract_act
                            else "Indian Statute / Template",
                            "summary": chunk[:350] + "...",
                        },
                    )
                )
                if len(records) >= max_chunks:
                    return records
    except Exception:
        return records
    return records


def _load_kanoongpt(max_records: int = 300) -> list[dict]:
    """Load KanoonGPT/indian-legal-documents using its true schema."""
    try:
        from datasets import load_dataset
    except ImportError:
        return []

    records: list[dict] = []
    try:
        ds = load_dataset("KanoonGPT/indian-legal-documents", split=f"train[:{max_records * 3}]")
        finance_kws = ("bank", "loan", "rbi", "reserve bank", "gold", "interest", "debt", "contract", "credit")
        for item in ds:
            text = clean_legal_text(item.get("text", ""))
            title = clean_legal_text(item.get("document_title", ""))
            short_desc = clean_legal_text(item.get("short_description", ""))
            if not text or len(text) < 120:
                continue
            hay = f"{title} {short_desc}".lower()
            if len(records) < max_records // 2 or any(kw in hay for kw in finance_kws):
                records.append(
                    format_instruction_record(
                        source_name="KanoonGPT/indian-legal-documents",
                        task="summarize",
                        input_text=f"{title}\n{text[:2500]}",
                        target_json={
                            "document_title": title,
                            "document_type": item.get("document_type", ""),
                            "issuing_authority": item.get("issuing_authority", ""),
                            "summary": short_desc or text[:320],
                        },
                    )
                )
            if len(records) >= max_records:
                break
    except Exception:
        return records
    return records


def _load_npci_indian_banking(max_records: int = 300) -> list[dict]:
    """Load NPCI/nemo-gym-indian-banking synthetic banking scenarios & policies."""
    try:
        from datasets import load_dataset
    except ImportError:
        return []

    records: list[dict] = []
    try:
        ds = load_dataset("NPCI/nemo-gym-indian-banking", split=f"train[:{max_records}]")
        for item in ds:
            opening = clean_legal_text(item.get("opening_message", ""))
            task_id = str(item.get("task_id", ""))
            scenario = item.get("user_scenario") or {}
            persona = clean_legal_text(str(scenario.get("persona", "")))
            rcp = item.get("responses_create_params") or {}
            sys_msgs = rcp.get("input") or []
            policy_text = ""
            if sys_msgs and isinstance(sys_msgs[0], dict):
                policy_text = clean_legal_text(sys_msgs[0].get("content", ""))

            if not opening:
                continue
            task_type = (
                "calculate_cost"
                if any(k in opening.lower() for k in ["emi", "ltv", "gold", "foreclosure", "rate", "interest", "fee"])
                else "detect_red_flags"
            )
            records.append(
                format_instruction_record(
                    source_name="NPCI/nemo-gym-indian-banking",
                    task=task_type,
                    input_text=f"Scenario: {persona}\nCustomer Query: {opening}\nPolicy Excerpt:\n{policy_text[:1500]}",
                    target_json={
                        "task_id": task_id,
                        "customer_intent": opening[:240],
                        "compliance_check": "Verify against RBI KFS, gold LTV/auction norms, and bank policy before execution.",
                    },
                )
            )
    except Exception:
        return records
    return records


def _load_ledgar_and_cuad(max_per_dataset: int = 250) -> list[dict]:
    """Load general clause classification corpora (LEDGAR & CUAD)."""
    try:
        from datasets import load_dataset
    except ImportError:
        return []

    records: list[dict] = []
    for ds_name, config, text_col, label_col in [
        ("lex_glue", "ledgar", "text", "label"),
        ("theatticusproject/cuad-qa", None, "context", "question"),
    ]:
        try:
            ds = load_dataset(ds_name, config, split=f"train[:{max_per_dataset}]")
            for item in ds:
                txt = clean_legal_text(str(item.get(text_col, "")))[:2000]
                if not txt:
                    continue
                records.append(
                    format_instruction_record(
                        source_name=ds_name,
                        task="detect_red_flags",
                        input_text=txt,
                        target_json={"clause_label": str(item.get(label_col, "legal_clause"))},
                    )
                )
        except Exception:
            continue
    return records


def load_huggingface_corpora(max_per_dataset: int = 250) -> list[dict]:
    return (
        _load_d_riti_pdfs(max_chunks=max_per_dataset)
        + _load_kanoongpt(max_records=max_per_dataset)
        + _load_npci_indian_banking(max_records=max_per_dataset)
        + _load_ledgar_and_cuad(max_per_dataset=max_per_dataset)
    )


# ---------------------------------------------------------------------------
# 5. Deduplication, EDA Report, Train/Val/Test Split & Export
# ---------------------------------------------------------------------------
def deduplicate_records(records: list[dict]) -> tuple[list[dict], int]:
    seen: set[str] = set()
    unique: list[dict] = []
    dups = 0
    for rec in records:
        key = f"{rec['task']}::{rec['prompt']}"
        if key in seen:
            dups += 1
            continue
        seen.add(key)
        unique.append(rec)
    return unique, dups


def build_unified_corpus(
    include_hf: bool = False,
    include_kaggle: bool = False,
    gold_csv_dir: Optional[Path] = None,
    max_per_hf: int = 250,
    seed: int = 42,
) -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    syn_records, tabular_rows = load_synthetic_multitask_records()
    rbi_records = load_rbi_circular_records()
    gold_profile, gold_stress_records = build_gold_stress_profile(
        gold_csv_dir=gold_csv_dir,
        include_kaggle=include_kaggle,
    )

    all_records = syn_records + rbi_records + gold_stress_records
    if include_hf:
        all_records.extend(load_huggingface_corpora(max_per_dataset=max_per_hf))

    all_records, duplicates_removed = deduplicate_records(all_records)

    rng = random.Random(seed)
    rng.shuffle(all_records)

    # Save unified JSONL + 80/10/10 train/val/test splits
    n_total = len(all_records)
    n_train = int(n_total * 0.8)
    n_val = int(n_total * 0.1)
    splits = {
        "unified_train.jsonl": all_records,
        "train.jsonl": all_records[:n_train],
        "val.jsonl": all_records[n_train : n_train + n_val],
        "test.jsonl": all_records[n_train + n_val :],
    }
    for fname, subset in splits.items():
        path = OUTPUT_DIR / fname
        with path.open("w", encoding="utf-8") as f:
            for rec in subset:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    # Save tabular feature matrix for scikit-learn multi-label/cost modeling
    if tabular_rows:
        if pd is not None:
            pd.DataFrame(tabular_rows).to_csv(OUTPUT_DIR / "tabular_contracts.csv", index=False)
        else:
            fieldnames = list(tabular_rows[0].keys())
            with (OUTPUT_DIR / "tabular_contracts.csv").open("w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(tabular_rows)

    # Save gold stress profile
    (OUTPUT_DIR / "gold_stress_profile.json").write_text(
        json.dumps(gold_profile, indent=2), encoding="utf-8"
    )

    # Compute & save EDA summary report
    source_counts = Counter(r["source"] for r in all_records)
    task_counts = Counter(r["task"] for r in all_records)
    flag_counts: Counter[str] = Counter()
    for row in tabular_rows:
        for fl in row["risk_flags"].split("|"):
            if fl:
                flag_counts[fl] += 1

    eda_report: dict[str, Any] = {
        "total_instruction_records": n_total,
        "duplicates_removed": duplicates_removed,
        "splits": {k: len(v) for k, v in splits.items() if k != "unified_train.jsonl"},
        "records_by_task": dict(task_counts),
        "records_by_source": dict(source_counts),
        "tabular_contracts_count": len(tabular_rows),
        "red_flag_distribution": dict(flag_counts.most_common()),
        "gold_stress_profile": gold_profile,
    }
    if tabular_rows:
        sanctioned_vals = np.array([float(r["sanctioned_amount_inr"]) for r in tabular_rows])
        apr_vals = np.array([float(r["true_effective_apr_pct"]) for r in tabular_rows])
        risk_vals = np.array([float(r["risk_score"]) for r in tabular_rows])
        eda_report["financial_stats"] = {
            "median_sanctioned_inr": round(float(np.median(sanctioned_vals)), 2),
            "median_true_apr_pct": round(float(np.median(apr_vals)), 2),
            "max_true_apr_pct": round(float(np.max(apr_vals)), 2),
            "mean_risk_score": round(float(np.mean(risk_vals)), 2),
        }

    (OUTPUT_DIR / "eda_report.json").write_text(
        json.dumps(eda_report, indent=2), encoding="utf-8"
    )

    print(f"Saved {n_total} unified training records to {OUT_PATH}")
    print(f"Tasks: {dict(task_counts)}")
    print(f"Splits: train={len(splits['train.jsonl'])}, val={len(splits['val.jsonl'])}, test={len(splits['test.jsonl'])}")
    return OUT_PATH


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Preprocess all LendGuard AI datasets")
    parser.add_argument("--include-hf", action="store_true", help="Load HuggingFace corpora")
    parser.add_argument("--include-kaggle", action="store_true", help="Download Kaggle gold CSVs via kagglehub")
    parser.add_argument("--gold-csv-dir", type=Path, default=None, help="Directory with Kaggle gold CSVs")
    parser.add_argument("--max-per-hf", type=int, default=250, help="Max records per HuggingFace corpus")
    args = parser.parse_args()
    build_unified_corpus(
        include_hf=args.include_hf,
        include_kaggle=args.include_kaggle,
        gold_csv_dir=args.gold_csv_dir,
        max_per_hf=args.max_per_hf,
    )
