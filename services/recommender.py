"""Smart Centre Recommendation Engine combining distance, queue load, capacity, and ML predictions."""

from datetime import datetime, timezone
import math


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Calculate great-circle distance in kilometers between two coordinates."""
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)
    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    return round(2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a)), 2)


def recommend_centres(
    centres: list,
    ml_engine,
    *,
    farmer_lat: float,
    farmer_lng: float,
    crop_type: str,
    quantity_quintals: float,
    now: datetime | None = None,
) -> list[dict]:
    """Score and rank procurement centres for a farmer's crop & location."""
    current = now or datetime.now(timezone.utc).replace(tzinfo=None)
    risk_penalty = {"Low": 0.0, "Medium": 12.0, "High": 28.0}
    candidates = []

    for centre in centres:
        queue_size = centre.active_queue_count()
        dist_km = haversine_km(farmer_lat, farmer_lng, centre.lat, centre.lng)
        supported = [c.strip() for c in centre.supported_crops.split(",") if c.strip()]
        supports_crop = crop_type in supported

        ml_pred = ml_engine.predict(
            queue_size=queue_size,
            active_counters=centre.active_counters,
            centre_capacity=centre.daily_capacity,
            avg_processing_time_min=centre.avg_service_minutes,
            quantity_quintals=quantity_quintals,
            hour_of_day=current.hour,
            day_of_week=current.weekday(),
            is_peak_season=centre.is_peak_season,
            crop_type=crop_type,
        )

        # Lower cost = better suitability (distance + wait time + congestion risk + crop mismatch)
        wait_min = ml_pred["predicted_wait_minutes"]
        delay_risk = ml_pred["delay_risk"]
        crop_penalty = 0.0 if supports_crop else 40.0
        cost = (dist_km * 1.35) + (wait_min * 0.85) + risk_penalty.get(delay_risk, 10.0) + crop_penalty
        suitability_score = round(max(12.0, min(99.0, 105.0 - cost)), 1)

        candidates.append(
            {
                **centre.to_dict(),
                "distance_km": dist_km,
                "supports_crop": supports_crop,
                "predicted_wait_minutes": wait_min,
                "delay_risk": delay_risk,
                "risk_probabilities": ml_pred["risk_probabilities"],
                "utilization_pct": ml_pred["utilization_pct"],
                "suitability_score": suitability_score,
                "is_recommended": False,
                "recommendation_reason": (
                    f"{dist_km} km away · ~{wait_min:.0f} min predicted wait · {delay_risk} congestion risk"
                ),
            }
        )

    candidates.sort(key=lambda c: (-c["suitability_score"], c["predicted_wait_minutes"], c["distance_km"]))
    if candidates:
        candidates[0]["is_recommended"] = True
        candidates[0]["recommendation_reason"] = (
            f"Best overall choice: {candidates[0]['distance_km']} km away, "
            f"~{candidates[0]['predicted_wait_minutes']:.0f} min wait, "
            f"{candidates[0]['delay_risk']} congestion risk."
        )
    return candidates
