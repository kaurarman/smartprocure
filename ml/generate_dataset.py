"""Generate realistic operational procurement dataset for ML training & evaluation."""

from pathlib import Path
import numpy as np
import pandas as pd

CROPS = ["Wheat", "Paddy", "Soybean", "Gram", "Mustard", "Cotton"]
CROP_HANDLING_FACTOR = {
    "Wheat": 1.00,
    "Paddy": 1.08,
    "Soybean": 1.04,
    "Gram": 0.96,
    "Mustard": 0.95,
    "Cotton": 1.18,
}


def generate_operational_dataset(n_samples: int = 3500, seed: int = 42) -> pd.DataFrame:
    """Create synthetic agricultural procurement queue data modeled on mandi operations."""
    rng = np.random.default_rng(seed)

    queue_size = rng.integers(0, 42, size=n_samples)
    active_counters = rng.integers(1, 9, size=n_samples)
    centre_capacity = rng.choice([90, 110, 120, 140, 160, 200], size=n_samples)
    avg_processing_time_min = np.round(rng.uniform(8.5, 16.5, size=n_samples), 2)
    quantity_quintals = np.round(rng.uniform(5.0, 65.0, size=n_samples), 1)
    hour_of_day = rng.integers(8, 19, size=n_samples)
    day_of_week = rng.integers(0, 7, size=n_samples)
    is_peak_season = rng.choice([0, 1], size=n_samples, p=[0.32, 0.68])
    crop_type = rng.choice(CROPS, size=n_samples)

    crop_factor = np.array([CROP_HANDLING_FACTOR[c] for c in crop_type])
    rush_hour_factor = np.where((hour_of_day >= 10) & (hour_of_day <= 14), 1.16, 1.0)
    peak_factor = np.where(is_peak_season == 1, 1.18, 0.92)
    utilization_ratio = np.clip((queue_size * 4.5) / np.maximum(centre_capacity, 1), 0.0, 2.0)

    # Queueing dynamics: M/M/c-inspired nonlinear wait + weighment/moisture inspection overhead
    queue_per_counter = queue_size / np.maximum(active_counters, 1)
    qty_overhead = (quantity_quintals / 25.0) * 2.8
    congestion_nonlinear = (utilization_ratio ** 1.45) * 14.0
    noise = rng.normal(0.0, 3.2, size=n_samples)

    actual_wait_minutes = (
        queue_per_counter * avg_processing_time_min * crop_factor * rush_hour_factor * peak_factor
        + qty_overhead
        + congestion_nonlinear
        + 4.5
        + noise
    )
    actual_wait_minutes = np.round(np.clip(actual_wait_minutes, 4.0, 210.0), 1)

    # Delay / congestion risk labels: Low (<= 28m), Medium (28m < w <= 55m), High (> 55m)
    delay_risk = np.where(
        actual_wait_minutes > 55.0,
        "High",
        np.where(actual_wait_minutes > 28.0, "Medium", "Low"),
    )

    df = pd.DataFrame(
        {
            "queue_size": queue_size,
            "active_counters": active_counters,
            "centre_capacity": centre_capacity,
            "avg_processing_time_min": avg_processing_time_min,
            "quantity_quintals": quantity_quintals,
            "hour_of_day": hour_of_day,
            "day_of_week": day_of_week,
            "is_peak_season": is_peak_season,
            "crop_type": crop_type,
            "queue_per_counter": np.round(queue_per_counter, 3),
            "utilization_ratio": np.round(utilization_ratio, 3),
            "actual_wait_minutes": actual_wait_minutes,
            "delay_risk": delay_risk,
        }
    )
    return df


def save_dataset(output_path: Path, n_samples: int = 3500) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df = generate_operational_dataset(n_samples=n_samples)
    df.to_csv(output_path, index=False)
    return output_path


if __name__ == "__main__":
    dest = Path(__file__).resolve().parent.parent / "data" / "procurement_operational_data.csv"
    save_dataset(dest)
    print(f"Generated operational dataset at {dest}")
