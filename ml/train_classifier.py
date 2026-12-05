"""Train fast tabular + NLP baseline models on preprocessed LendGuard AI features.

Produces:
- Multi-label TF-IDF + OneVsRest LogisticRegression classifier for contract/clause red flags
- GradientBoosting / Ridge regressor for Risk Score prediction
- Evaluation metrics JSON saved to ml/outputs/classifier_metrics.json
"""

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import classification_report, f1_score, mean_absolute_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.multiclass import OneVsRestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import MultiLabelBinarizer, StandardScaler


ROOT_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT_DIR / "ml" / "outputs"
TABULAR_PATH = OUTPUT_DIR / "tabular_contracts.csv"

NUMERIC_COLS = [
    "sanctioned_amount_inr",
    "upfront_deductions_inr",
    "net_disbursed_inr",
    "total_interest_inr",
    "total_fees_inr",
    "total_payable_inr",
    "true_effective_apr_pct",
    "cost_of_credit_pct",
    "has_kfs",
]


def train_and_evaluate_baselines(tabular_path: Path = TABULAR_PATH) -> dict:
    if not tabular_path.exists():
        raise FileNotFoundError(f"Missing {tabular_path}. Run ml/data_prep.py first.")

    df = pd.read_csv(tabular_path)
    df["contract_text"] = df["contract_text"].fillna("")
    df["risk_flags"] = df["risk_flags"].fillna("")
    for col in NUMERIC_COLS:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)

    flag_lists = [
        [fl for fl in str(val).split("|") if fl]
        for val in df["risk_flags"]
    ]
    mlb = MultiLabelBinarizer()
    Y_flags = mlb.fit_transform(flag_lists)

    train_idx, test_idx = train_test_split(
        np.arange(len(df)),
        test_size=0.2,
        random_state=42,
        stratify=df["loan_type"],
    )

    X_train = df.iloc[train_idx]
    X_test = df.iloc[test_idx]
    Y_train, Y_test = Y_flags[train_idx], Y_flags[test_idx]

    features = ColumnTransformer(
        transformers=[
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), max_features=3000), "contract_text"),
            ("num", StandardScaler(), NUMERIC_COLS),
        ]
    )

    clf_pipeline = Pipeline(
        steps=[
            ("features", features),
            ("clf", OneVsRestClassifier(LogisticRegression(max_iter=1000, class_weight="balanced"))),
        ]
    )
    clf_pipeline.fit(X_train, Y_train)
    Y_pred = clf_pipeline.predict(X_test)

    micro_f1 = round(float(f1_score(Y_test, Y_pred, average="micro", zero_division=0)), 4)
    macro_f1 = round(float(f1_score(Y_test, Y_pred, average="macro", zero_division=0)), 4)

    # Risk score regressor
    reg_pipeline = Pipeline(
        steps=[
            ("features", features),
            ("reg", RandomForestRegressor(n_estimators=150, random_state=42)),
        ]
    )
    reg_pipeline.fit(X_train, X_train["risk_score"].values)
    score_pred = reg_pipeline.predict(X_test)
    score_mae = round(float(mean_absolute_error(X_test["risk_score"].values, score_pred)), 3)
    score_r2 = round(float(r2_score(X_test["risk_score"].values, score_pred)), 4)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "red_flag_classifier": clf_pipeline,
            "risk_score_regressor": reg_pipeline,
            "flag_classes": list(mlb.classes_),
            "numeric_cols": NUMERIC_COLS,
        },
        OUTPUT_DIR / "lendguard_sklearn_bundle.joblib",
    )

    per_class = classification_report(
        Y_test,
        Y_pred,
        target_names=list(mlb.classes_),
        output_dict=True,
        zero_division=0,
    )
    metrics = {
        "train_samples": int(len(X_train)),
        "test_samples": int(len(X_test)),
        "num_red_flag_classes": int(len(mlb.classes_)),
        "flag_micro_f1": micro_f1,
        "flag_macro_f1": macro_f1,
        "risk_score_mae": score_mae,
        "risk_score_r2": score_r2,
        "per_flag_f1": {
            cls: round(float(per_class[cls]["f1-score"]), 4)
            for cls in mlb.classes_
        },
    }
    (OUTPUT_DIR / "classifier_metrics.json").write_text(
        json.dumps(metrics, indent=2), encoding="utf-8"
    )
    print(json.dumps(metrics, indent=2))
    return metrics


if __name__ == "__main__":
    train_and_evaluate_baselines()
