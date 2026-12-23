"""Train, tune, and evaluate supervised fraud models and Isolation Forest.

Models:
1. Baseline: Logistic Regression (median-imputed + scaled, balanced class weights)
2. Random Forest Classifier (median-imputed, balanced_subsample)
3. LightGBM Classifier (native NaN handling, early stopping on Validation)
4. Isolation Forest (unsupervised anomaly detection, fit without labels)

All models are fit strictly on `train` (`tx_day <= 120`), tuned on `val`
(`121 <= tx_day <= 150`), and evaluated on unseen `test` (`tx_day >= 151`).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from src.features.build_features import FEATURE_COLUMNS, PROCESSED_DIR

logger = logging.getLogger(__name__)

MODELS_DIR = Path("models")
EVAL_REPORT_PATH = Path("docs/model_evaluation.md")


def compute_classification_metrics(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    threshold: float = 0.5,
) -> dict:
    """Compute imbalanced classification metrics including PR-AUC, ROC-AUC, FPR, FNR."""
    y_pred = (y_prob >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred).ravel()
    fpr = fp / max(fp + tn, 1)
    fnr = fn / max(fn + tp, 1)
    return {
        "threshold": round(float(threshold), 4),
        "roc_auc": round(float(roc_auc_score(y_true, y_prob)), 4),
        "pr_auc": round(float(average_precision_score(y_true, y_prob)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "fpr": round(float(fpr), 4),
        "fnr": round(float(fnr), 4),
        "tn": int(tn),
        "fp": int(fp),
        "fn": int(fn),
        "tp": int(tp),
    }


def find_best_f1_threshold(y_true: np.ndarray, y_prob: np.ndarray) -> float:
    """Find probability threshold maximizing F1 on the validation split."""
    precisions, recalls, thresholds = precision_recall_curve(y_true, y_prob)
    f1s = (2 * precisions[:-1] * recalls[:-1]) / np.maximum(
        precisions[:-1] + recalls[:-1], 1e-12
    )
    best_idx = int(np.argmax(f1s))
    return float(thresholds[best_idx])


def train_and_evaluate(
    processed_dir: Path = PROCESSED_DIR,
    models_dir: Path = MODELS_DIR,
) -> dict:
    """Train all models, evaluate on Validation & Test, and persist artifacts."""
    models_dir.mkdir(parents=True, exist_ok=True)
    logger.info("Loading features_matrix.parquet...")
    df = pd.read_parquet(processed_dir / "features_matrix.parquet")

    train_df = df[df["split"] == "train"]
    val_df = df[df["split"] == "val"]
    test_df = df[df["split"] == "test"]

    X_train, y_train = train_df[FEATURE_COLUMNS], train_df["is_fraud"].to_numpy()
    X_val, y_val = val_df[FEATURE_COLUMNS], val_df["is_fraud"].to_numpy()
    X_test, y_test = test_df[FEATURE_COLUMNS], test_df["is_fraud"].to_numpy()

    results: dict = {
        "split_sizes": {
            "train": len(train_df),
            "val": len(val_df),
            "test": len(test_df),
        },
        "fraud_rates": {
            "train": round(float(y_train.mean()), 4),
            "val": round(float(y_val.mean()), 4),
            "test": round(float(y_test.mean()), 4),
        },
        "models": {},
    }

    # 1. Baseline: Logistic Regression
    logger.info("Training Baseline Logistic Regression...")
    logreg = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
        ("clf", LogisticRegression(max_iter=500, C=0.5, class_weight="balanced", random_state=42)),
    ])
    logreg.fit(X_train, y_train)
    joblib.dump(logreg, models_dir / "logreg_pipeline.joblib")

    lr_val_prob = logreg.predict_proba(X_val)[:, 1]
    lr_thresh = find_best_f1_threshold(y_val, lr_val_prob)
    lr_test_prob = logreg.predict_proba(X_test)[:, 1]
    results["models"]["logistic_regression"] = {
        "val": compute_classification_metrics(y_val, lr_val_prob, lr_thresh),
        "test_default_0.5": compute_classification_metrics(y_test, lr_test_prob, 0.5),
        "test_tuned": compute_classification_metrics(y_test, lr_test_prob, lr_thresh),
    }

    # 2. Random Forest
    logger.info("Training Random Forest...")
    rf = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("clf", RandomForestClassifier(
            n_estimators=150,
            max_depth=14,
            min_samples_leaf=10,
            class_weight="balanced_subsample",
            n_jobs=-1,
            random_state=42,
        )),
    ])
    rf.fit(X_train, y_train)
    joblib.dump(rf, models_dir / "rf_pipeline.joblib")

    rf_val_prob = rf.predict_proba(X_val)[:, 1]
    rf_thresh = find_best_f1_threshold(y_val, rf_val_prob)
    rf_test_prob = rf.predict_proba(X_test)[:, 1]
    results["models"]["random_forest"] = {
        "val": compute_classification_metrics(y_val, rf_val_prob, rf_thresh),
        "test_default_0.5": compute_classification_metrics(y_test, rf_test_prob, 0.5),
        "test_tuned": compute_classification_metrics(y_test, rf_test_prob, rf_thresh),
    }

    # 3. LightGBM (with early stopping on Validation)
    logger.info("Training LightGBM with validation early stopping...")
    lgbm = lgb.LGBMClassifier(
        n_estimators=1000,
        learning_rate=0.05,
        num_leaves=63,
        min_child_samples=50,
        subsample=0.8,
        subsample_freq=1,
        colsample_bytree=0.8,
        class_weight="balanced",
        random_state=42,
        n_jobs=-1,
        verbose=-1,
    )
    lgbm.fit(
        X_train,
        y_train,
        eval_set=[(X_val, y_val)],
        eval_metric="average_precision",
        callbacks=[lgb.early_stopping(stopping_rounds=50, verbose=False)],
    )
    joblib.dump(lgbm, models_dir / "lgbm_model.joblib")

    lgb_val_prob = lgbm.predict_proba(X_val)[:, 1]
    lgb_thresh = find_best_f1_threshold(y_val, lgb_val_prob)
    lgb_test_prob = lgbm.predict_proba(X_test)[:, 1]
    results["models"]["lightgbm"] = {
        "best_iteration": int(lgbm.best_iteration_),
        "val": compute_classification_metrics(y_val, lgb_val_prob, lgb_thresh),
        "test_default_0.5": compute_classification_metrics(y_test, lgb_test_prob, 0.5),
        "test_tuned": compute_classification_metrics(y_test, lgb_test_prob, lgb_thresh),
    }

    # Top feature importances from LightGBM
    imp = pd.Series(lgbm.feature_importances_, index=FEATURE_COLUMNS).sort_values(ascending=False)
    results["top_features"] = imp.head(15).to_dict()

    # 4. Unsupervised Isolation Forest (fit on Train features WITHOUT labels)
    logger.info("Training Unsupervised Isolation Forest...")
    iso = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
        ("iso", IsolationForest(
            n_estimators=150,
            contamination=0.035,
            max_samples=50000,
            random_state=42,
            n_jobs=-1,
        )),
    ])
    iso.fit(X_train)
    joblib.dump(iso, models_dir / "iso_forest_pipeline.joblib")

    # Negate decision_function so higher = more anomalous
    test_anom_raw = -iso.decision_function(X_test)
    test_anom_flag = (iso.predict(X_test) == -1).astype(int)
    results["isolation_forest_test"] = {
        "flagged_anomaly_count": int(test_anom_flag.sum()),
        "flagged_anomaly_pct": round(float(test_anom_flag.mean() * 100), 2),
        "fraud_rate_among_anomalies_pct": round(
            float(y_test[test_anom_flag == 1].mean() * 100), 2
        ),
        "fraud_rate_among_normal_pct": round(
            float(y_test[test_anom_flag == 0].mean() * 100), 2
        ),
        "anom_score_roc_auc_against_fraud": round(
            float(roc_auc_score(y_test, test_anom_raw)), 4
        ),
    }

    metrics_path = models_dir / "model_metrics.json"
    metrics_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    logger.info("Saved metrics to %s", metrics_path)
    write_evaluation_report(results)
    return results


def write_evaluation_report(results: dict, path: Path = EVAL_REPORT_PATH) -> None:
    """Write model comparison and limitations documentation."""
    m = results["models"]
    iso = results["isolation_forest_test"]
    lines = [
        "# Phase 4: Model Training & Evaluation Report",
        "",
        "## 1. Chronological Split Summary (Zero Future Leakage)",
        f"- **Train (`tx_day <= 120`):** {results['split_sizes']['train']:,} rows (fraud rate: {results['fraud_rates']['train']*100:.2f}%)",
        f"- **Validation (`121 <= tx_day <= 150`):** {results['split_sizes']['val']:,} rows (fraud rate: {results['fraud_rates']['val']*100:.2f}%)",
        f"- **Test (`tx_day >= 151`):** {results['split_sizes']['test']:,} rows (fraud rate: {results['fraud_rates']['test']*100:.2f}%)",
        "",
        "## 2. Why Accuracy Is Misleading (Imbalanced Fraud)",
        "With ~3.5% fraud, a trivial classifier predicting 'Non-Fraud' for every transaction achieves ~96.5% accuracy while catching **0%** of fraud. Therefore, we evaluate **PR-AUC (Average Precision)**, **ROC-AUC**, **Precision**, **Recall**, **F1**, **FPR**, and **FNR**.",
        "",
        "## 3. Unseen Test Set Comparison (Validation-Tuned Threshold)",
        "| Model | ROC-AUC | PR-AUC | Precision | Recall | F1 | FPR | FNR | Tuned Threshold |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for name, label in [
        ("logistic_regression", "Logistic Regression (Baseline)"),
        ("random_forest", "Random Forest"),
        ("lightgbm", "LightGBM"),
    ]:
        t = m[name]["test_tuned"]
        lines.append(
            f"| {label} | {t['roc_auc']} | {t['pr_auc']} | {t['precision']} | {t['recall']} | {t['f1']} | {t['fpr']} | {t['fnr']} | {t['threshold']} |"
        )

    lines.extend([
        "",
        "## 4. Unsupervised Isolation Forest (Test Split)",
        f"- **Flagged as Anomalous:** {iso['flagged_anomaly_count']:,} ({iso['flagged_anomaly_pct']}%)",
        f"- **Fraud Rate inside Anomalies:** {iso['fraud_rate_among_anomalies_pct']}% vs **Normal:** {iso['fraud_rate_among_normal_pct']}%",
        f"- **Note:** Isolation Forest detects *statistical unusualness*, not confirmed fraud.",
        "",
        "## 5. Top LightGBM Features (Split Gain Count)",
        "| Feature | Importance |",
        "|---|---|",
    ])
    for feat, val in results["top_features"].items():
        lines.append(f"| `{feat}` | {val} |")

    lines.extend([
        "",
        "## 6. Model Limitations & Bias",
        "- `class_weight='balanced'` improves recall on minority fraud but produces uncalibrated probabilities that overestimate absolute fraud likelihood; probabilities must be treated as relative ranking signals.",
        "- Models exclude anonymized `V1`-`V339` columns to preserve human-readable explainability for investigators.",
        "- Temporal drift across the 6-month window means thresholds tuned on Month 5 require periodic recalibration.",
    ])

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")
    logger.info("Evaluation report written to %s", path)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    res = train_and_evaluate()
    print(json.dumps(res, indent=2))
