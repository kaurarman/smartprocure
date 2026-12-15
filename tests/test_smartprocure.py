"""End-to-end API, ML, Recommendation, and Multilingual Voice tests for SmartProcure."""

import pytest

from app import create_app
from database import db


@pytest.fixture()
def client(tmp_path):
    tmp_db = tmp_path / "smartprocure_test.db"

    test_app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_db.as_posix()}",
            "DB_MODE": "sqlite",
        }
    )
    with test_app.test_client() as test_client:
        yield test_client

    with test_app.app_context():
        db.session.remove()
        db.engine.dispose()


def test_health_and_seeded_data(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.get_json()
    assert data["status"] == "ok"
    assert data["centres_count"] >= 5
    assert data["farmers_count"] >= 5


def test_ml_prediction_and_metrics(client):
    metrics_res = client.get("/api/ml/metrics")
    assert metrics_res.status_code == 200
    metrics = metrics_res.get_json()
    assert metrics["regression"]["r2_score"] > 0.75
    assert metrics["classification"]["accuracy"] > 0.75

    low_res = client.post(
        "/api/ml/predict",
        json={"queue_size": 2, "active_counters": 5, "centre_capacity": 150, "avg_processing_time_min": 10},
    )
    high_res = client.post(
        "/api/ml/predict",
        json={"queue_size": 32, "active_counters": 2, "centre_capacity": 100, "avg_processing_time_min": 15},
    )
    assert low_res.status_code == 200
    assert high_res.status_code == 200
    assert low_res.get_json()["predicted_wait_minutes"] < high_res.get_json()["predicted_wait_minutes"]
    assert high_res.get_json()["delay_risk"] == "High"


def test_end_to_end_farmer_to_officer_procurement_flow(client):
    # 1. Register new farmer
    reg_res = client.post(
        "/api/farmers",
        json={
            "name": "Devendra Patel",
            "phone": "9826099988",
            "village": "Betma",
            "district": "Indore",
            "preferred_language": "hi",
            "lat": 22.685,
            "lng": 75.612,
        },
    )
    assert reg_res.status_code == 201
    farmer_id = reg_res.get_json()["farmer"]["id"]

    # 2. Recommend centre
    rec_res = client.post(
        "/api/recommend",
        json={
            "lat": 22.685,
            "lng": 75.612,
            "crop_type": "Wheat",
            "quantity_quintals": 30,
            "language": "hi",
            "farmer_name": "Devendra Patel",
        },
    )
    assert rec_res.status_code == 200
    recs = rec_res.get_json()["recommendations"]
    assert len(recs) >= 5
    assert recs[0]["is_recommended"] is True
    best_centre_id = recs[0]["id"]

    # 3. Book virtual token
    tok_res = client.post(
        "/api/tokens",
        json={
            "farmer_id": farmer_id,
            "centre_id": best_centre_id,
            "crop_type": "Wheat",
            "quantity_quintals": 30,
        },
    )
    assert tok_res.status_code == 201
    token = tok_res.get_json()["token"]
    assert token["status"] == "WAITING"
    assert tok_res.get_json()["voice_alert"]["language"] == "hi"

    # 4. Officer calls & verifies procurement
    call_res = client.post(f"/api/tokens/{token['id']}/call")
    assert call_res.status_code == 200
    assert call_res.get_json()["token"]["status"] == "CALLED"

    proc_res = client.post(
        f"/api/tokens/{token['id']}/verify-procure",
        json={
            "weighed_qty_qtl": 29.5,
            "moisture_pct": 11.2,
            "quality_grade": "A",
            "payment_status": "INITIATED",
        },
    )
    assert proc_res.status_code == 201
    proc_data = proc_res.get_json()["token"]
    assert proc_data["status"] == "COMPLETED"
    assert proc_data["procurement"]["total_amount"] > 0
    payment_id = proc_data["payment"]["id"]

    # 5. Settle MSP payment
    settle_res = client.post(f"/api/payments/{payment_id}/settle")
    assert settle_res.status_code == 200
    assert settle_res.get_json()["payment"]["payment_status"] == "SETTLED"


def test_multilingual_voice_alerts(client):
    for lang in ["en", "hi", "mr", "pa"]:
        res = client.post(
            "/api/tts/alert-text",
            json={
                "event": "token_status",
                "language": lang,
                "token_number": "IND-01-105",
                "centre_name": "Sanwer Mandi",
                "queue_position": 3,
                "wait_minutes": 18,
                "delay_risk": "Low",
            },
        )
        assert res.status_code == 200
        body = res.get_json()
        assert body["language"] == lang
        assert "IND-01-105" in body["text"]


def test_web_pages_and_analytics_endpoint(client):
    for route in ["/", "/farmer", "/officer", "/analytics"]:
        res = client.get(route)
        assert res.status_code == 200
        assert b"SMARTPROCURE" in res.data

    an_res = client.get("/api/analytics/summary")
    assert an_res.status_code == 200
    summary = an_res.get_json()
    assert summary["kpis"]["total_centres"] >= 5
    assert len(summary["centre_stats"]) >= 5
    assert "ml_metrics" in summary
