"""Runtime ML inference engine for waiting-time prediction & delay-risk classification."""

import json
from pathlib import Path
import joblib
import pandas as pd

from ml.train_models import FEATURE_COLUMNS, train_and_evaluate


class MLEngine:
    """Loads serialized Random Forest models (auto-training if missing) and runs predictions."""

    def __init__(self, base_dir: Path | None = None):
        self.base_dir = base_dir or Path(__file__).resolve().parent.parent
        self.artifacts_dir = self.base_dir / "ml" / "artifacts"
        self.wait_model_path = self.artifacts_dir / "wait_time_rf.joblib"
        self.risk_model_path = self.artifacts_dir / "delay_risk_rf.joblib"
        self.metrics_path = self.artifacts_dir / "metrics.json"
        self.wait_model = None
        self.risk_model = None
        self.metrics = {}

    def ensure_loaded(self) -> None:
        if self.wait_model is not None and self.risk_model is not None:
            return
        if not self.wait_model_path.exists() or not self.risk_model_path.exists():
            self.metrics = train_and_evaluate(self.base_dir)
        self.wait_model = joblib.load(self.wait_model_path)
        self.risk_model = joblib.load(self.risk_model_path)
        if self.metrics_path.exists():
            self.metrics = json.loads(self.metrics_path.read_text(encoding="utf-8"))

    def retrain(self) -> dict:
        self.metrics = train_and_evaluate(self.base_dir)
        self.wait_model = joblib.load(self.wait_model_path)
        self.risk_model = joblib.load(self.risk_model_path)
        return self.metrics

    def predict(
        self,
        *,
        queue_size: int,
        active_counters: int,
        centre_capacity: int,
        avg_processing_time_min: float,
        quantity_quintals: float = 20.0,
        hour_of_day: int = 11,
        day_of_week: int = 1,
        is_peak_season: bool = True,
        crop_type: str = "Wheat",
    ) -> dict:
        """Predict farmer waiting time (minutes) and congestion delay risk (Low/Medium/High)."""
        self.ensure_loaded()

        safe_counters = max(1, int(active_counters))
        safe_capacity = max(1, int(centre_capacity))
        queue_per_counter = round(float(queue_size) / safe_counters, 3)
        utilization_ratio = round(min(2.0, (float(queue_size) * 4.5) / safe_capacity), 3)

        row = pd.DataFrame(
            [
                {
                    "queue_size": int(queue_size),
                    "active_counters": safe_counters,
                    "centre_capacity": safe_capacity,
                    "avg_processing_time_min": float(avg_processing_time_min),
                    "quantity_quintals": float(quantity_quintals),
                    "hour_of_day": int(hour_of_day),
                    "day_of_week": int(day_of_week),
                    "is_peak_season": 1 if is_peak_season else 0,
                    "queue_per_counter": queue_per_counter,
                    "utilization_ratio": utilization_ratio,
                    "crop_type": crop_type,
                }
            ],
            columns=FEATURE_COLUMNS,
        )

        pred_wait = float(self.wait_model.predict(row)[0])
        pred_wait = round(max(4.0, pred_wait), 1)

        risk_label = str(self.risk_model.predict(row)[0])
        proba_values = self.risk_model.predict_proba(row)[0]
        class_labels = [str(c) for c in self.risk_model.classes_]
        risk_probabilities = {
            cls: round(float(prob) * 100.0, 1) for cls, prob in zip(class_labels, proba_values)
        }

        return {
            "predicted_wait_minutes": pred_wait,
            "delay_risk": risk_label,
            "risk_probabilities": risk_probabilities,
            "queue_per_counter": queue_per_counter,
            "utilization_pct": round(min(100.0, utilization_ratio * 100.0), 1),
        }

    def get_metrics(self) -> dict:
        self.ensure_loaded()
        return self.metrics
