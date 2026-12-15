"""Train and evaluate Random Forest Regression & Classification models for SmartProcure."""

import json
from pathlib import Path
import joblib
import matplotlib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    r2_score,
    root_mean_squared_error,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from ml.generate_dataset import save_dataset  # noqa: E402

FEATURE_COLUMNS = [
    "queue_size",
    "active_counters",
    "centre_capacity",
    "avg_processing_time_min",
    "quantity_quintals",
    "hour_of_day",
    "day_of_week",
    "is_peak_season",
    "queue_per_counter",
    "utilization_ratio",
    "crop_type",
]

NUMERIC_FEATURES = [
    "queue_size",
    "active_counters",
    "centre_capacity",
    "avg_processing_time_min",
    "quantity_quintals",
    "hour_of_day",
    "day_of_week",
    "is_peak_season",
    "queue_per_counter",
    "utilization_ratio",
]

CATEGORICAL_FEATURES = ["crop_type"]
RISK_ORDER = ["Low", "Medium", "High"]


def build_preprocessor() -> ColumnTransformer:
    return ColumnTransformer(
        transformers=[
            ("num", "passthrough", NUMERIC_FEATURES),
            ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES),
        ]
    )


def train_and_evaluate(base_dir: Path | None = None) -> dict:
    """Train Random Forest wait-time regressor and delay-risk classifier, saving artifacts and plots."""
    root = base_dir or Path(__file__).resolve().parent.parent
    data_path = root / "data" / "procurement_operational_data.csv"
    artifacts_dir = root / "ml" / "artifacts"
    charts_dir = root / "static" / "charts"

    artifacts_dir.mkdir(parents=True, exist_ok=True)
    charts_dir.mkdir(parents=True, exist_ok=True)

    if not data_path.exists():
        save_dataset(data_path)

    df = pd.read_csv(data_path)
    X = df[FEATURE_COLUMNS]
    y_wait = df["actual_wait_minutes"]
    y_risk = df["delay_risk"]

    X_train, X_test, y_wait_train, y_wait_test, y_risk_train, y_risk_test = train_test_split(
        X, y_wait, y_risk, test_size=0.2, random_state=42, stratify=y_risk
    )

    wait_pipeline = Pipeline(
        steps=[
            ("prep", build_preprocessor()),
            (
                "model",
                RandomForestRegressor(
                    n_estimators=140,
                    max_depth=14,
                    min_samples_leaf=2,
                    random_state=42,
                    n_jobs=-1,
                ),
            ),
        ]
    )
    wait_pipeline.fit(X_train, y_wait_train)
    wait_preds = wait_pipeline.predict(X_test)

    risk_pipeline = Pipeline(
        steps=[
            ("prep", build_preprocessor()),
            (
                "model",
                RandomForestClassifier(
                    n_estimators=140,
                    max_depth=14,
                    min_samples_leaf=2,
                    class_weight="balanced_subsample",
                    random_state=42,
                    n_jobs=-1,
                ),
            ),
        ]
    )
    risk_pipeline.fit(X_train, y_risk_train)
    risk_preds = risk_pipeline.predict(X_test)

    mae = float(mean_absolute_error(y_wait_test, wait_preds))
    rmse = float(root_mean_squared_error(y_wait_test, wait_preds))
    r2 = float(r2_score(y_wait_test, wait_preds))

    acc = float(accuracy_score(y_risk_test, risk_preds))
    f1_macro = float(f1_score(y_risk_test, risk_preds, average="macro"))
    cm = confusion_matrix(y_risk_test, risk_preds, labels=RISK_ORDER).tolist()

    feature_names = wait_pipeline.named_steps["prep"].get_feature_names_out()
    importances = wait_pipeline.named_steps["model"].feature_importances_
    importance_pairs = sorted(
        [
            {"feature": name.replace("num__", "").replace("cat__", ""), "importance": round(float(imp), 4)}
            for name, imp in zip(feature_names, importances)
        ],
        key=lambda x: x["importance"],
        reverse=True,
    )[:8]

    metrics = {
        "dataset_rows": int(len(df)),
        "train_rows": int(len(X_train)),
        "test_rows": int(len(X_test)),
        "regression": {
            "algorithm": "RandomForestRegressor",
            "mae_minutes": round(mae, 2),
            "rmse_minutes": round(rmse, 2),
            "r2_score": round(r2, 4),
        },
        "classification": {
            "algorithm": "RandomForestClassifier",
            "accuracy": round(acc, 4),
            "macro_f1": round(f1_macro, 4),
            "labels": RISK_ORDER,
            "confusion_matrix": cm,
        },
        "top_feature_importances": importance_pairs,
    }

    joblib.dump(wait_pipeline, artifacts_dir / "wait_time_rf.joblib")
    joblib.dump(risk_pipeline, artifacts_dir / "delay_risk_rf.joblib")
    (artifacts_dir / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    # Generate Matplotlib evaluation figure for analytics & project report
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), dpi=130)

    sample_idx = np.linspace(0, len(y_wait_test) - 1, min(250, len(y_wait_test)), dtype=int)
    axes[0].scatter(
        y_wait_test.iloc[sample_idx],
        wait_preds[sample_idx],
        alpha=0.65,
        color="#2e7d32",
        edgecolors="#1b5e20",
        s=28,
    )
    max_val = max(float(y_wait_test.max()), float(wait_preds.max()))
    axes[0].plot([0, max_val], [0, max_val], "--", color="#bf360c", linewidth=1.6, label="Ideal Fit")
    axes[0].set_title(f"Random Forest Wait-Time Prediction (R²={r2:.3f}, MAE={mae:.1f}m)")
    axes[0].set_xlabel("Actual Waiting Time (min)")
    axes[0].set_ylabel("Predicted Waiting Time (min)")
    axes[0].grid(alpha=0.25)
    axes[0].legend()

    feats = [item["feature"] for item in reversed(importance_pairs)]
    imps = [item["importance"] for item in reversed(importance_pairs)]
    axes[1].barh(feats, imps, color="#8d4e2a")
    axes[1].set_title("Top Feature Importances (Wait-Time Model)")
    axes[1].set_xlabel("Relative Importance")
    axes[1].grid(axis="x", alpha=0.25)

    plt.tight_layout()
    fig.savefig(charts_dir / "model_evaluation.png")
    plt.close(fig)

    return metrics


if __name__ == "__main__":
    results = train_and_evaluate()
    print(json.dumps(results, indent=2))
