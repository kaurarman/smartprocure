"""Seed realistic agricultural procurement centres, farmers, tokens, procurements, and payments."""

from datetime import datetime, timedelta, timezone
import random
from config import Config
from database import Centre, Farmer, HistoricalQueueLog, Payment, Procurement, Token, db


def seed_database(predict_fn=None) -> None:
    """Populate initial demo data if the database is empty."""
    if Centre.query.first() is not None:
        return

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    today_str = now.strftime("%Y-%m-%d")

    centres = [
        Centre(
            code="IND-01",
            name="Laxmibai Nagar Krishi Upaj Mandi",
            district="Indore",
            state="Madhya Pradesh",
            lat=22.7533,
            lng=75.8705,
            total_counters=8,
            active_counters=5,
            daily_capacity=160,
            avg_service_minutes=11.0,
            is_peak_season=True,
            supported_crops="Wheat,Soybean,Gram,Mustard",
        ),
        Centre(
            code="IND-02",
            name="Sanwer Cooperative Procurement Centre",
            district="Indore",
            state="Madhya Pradesh",
            lat=22.9718,
            lng=75.8266,
            total_counters=6,
            active_counters=5,
            daily_capacity=140,
            avg_service_minutes=10.5,
            is_peak_season=True,
            supported_crops="Wheat,Soybean,Gram,Paddy",
        ),
        Centre(
            code="DWS-01",
            name="Dewas APMC MSP Intake Yard",
            district="Dewas",
            state="Madhya Pradesh",
            lat=22.9676,
            lng=76.0534,
            total_counters=6,
            active_counters=3,
            daily_capacity=110,
            avg_service_minutes=13.5,
            is_peak_season=True,
            supported_crops="Wheat,Soybean,Cotton,Gram",
        ),
        Centre(
            code="MHW-01",
            name="Mhow Grain & Warehouse Centre",
            district="Indore",
            state="Madhya Pradesh",
            lat=22.5525,
            lng=75.7565,
            total_counters=5,
            active_counters=4,
            daily_capacity=100,
            avg_service_minutes=11.5,
            is_peak_season=False,
            supported_crops="Wheat,Paddy,Mustard,Gram",
        ),
        Centre(
            code="UJN-01",
            name="Ujjain Chimanganj Mandi Yard",
            district="Ujjain",
            state="Madhya Pradesh",
            lat=23.1994,
            lng=75.7849,
            total_counters=10,
            active_counters=4,
            daily_capacity=200,
            avg_service_minutes=12.5,
            is_peak_season=True,
            supported_crops="Wheat,Soybean,Gram,Mustard,Cotton",
        ),
    ]
    db.session.add_all(centres)
    db.session.flush()

    farmers = [
        Farmer(
            name="Ramesh Patidar",
            phone="9826011101",
            village="Mangliya",
            district="Indore",
            state="Madhya Pradesh",
            preferred_language="hi",
            lat=22.8050,
            lng=75.9150,
            kisan_id="KISAN-MP-10421",
        ),
        Farmer(
            name="Harpreet Singh Gill",
            phone="9826011102",
            village="Rau",
            district="Indore",
            state="Madhya Pradesh",
            preferred_language="pa",
            lat=22.6345,
            lng=75.8124,
            kisan_id="KISAN-MP-10422",
        ),
        Farmer(
            name="Suresh Deshmukh",
            phone="9826011103",
            village="Hatod",
            district="Indore",
            state="Madhya Pradesh",
            preferred_language="mr",
            lat=22.7962,
            lng=75.7351,
            kisan_id="KISAN-MP-10423",
        ),
        Farmer(
            name="Kavita Verma",
            phone="9826011104",
            village="Kshipra",
            district="Dewas",
            state="Madhya Pradesh",
            preferred_language="hi",
            lat=22.8832,
            lng=75.9781,
            kisan_id="KISAN-MP-10424",
        ),
        Farmer(
            name="Mohanlal Choudhary",
            phone="9826011105",
            village="Depalpur",
            district="Indore",
            state="Madhya Pradesh",
            preferred_language="en",
            lat=22.8520,
            lng=75.5450,
            kisan_id="KISAN-MP-10425",
        ),
    ]
    db.session.add_all(farmers)
    db.session.flush()

    def _estimate(centre: Centre, queue_sz: int, crop: str, qty: float):
        if predict_fn is not None:
            return predict_fn(
                queue_size=queue_sz,
                active_counters=centre.active_counters,
                centre_capacity=centre.daily_capacity,
                avg_processing_time_min=centre.avg_service_minutes,
                quantity_quintals=qty,
                hour_of_day=now.hour,
                day_of_week=now.weekday(),
                is_peak_season=centre.is_peak_season,
                crop_type=crop,
            )
        wait = max(8.0, (queue_sz / max(1, centre.active_counters)) * centre.avg_service_minutes)
        risk = "High" if wait > 55 else ("Medium" if wait > 28 else "Low")
        return {"predicted_wait_minutes": round(wait, 1), "delay_risk": risk}

    # Create realistic queue backlog across centres so ML recommendation differentiates Low/Medium/High congestion
    active_counts = {
        centres[0].id: 14,  # Laxmibai Nagar -> Medium
        centres[1].id: 4,   # Sanwer -> Low (great alternative!)
        centres[2].id: 22,  # Dewas -> High congestion
        centres[3].id: 3,   # Mhow -> Low
        centres[4].id: 18,  # Ujjain -> High
    }

    token_seq = 101
    sample_crops = ["Wheat", "Soybean", "Gram", "Mustard", "Paddy"]
    created_tokens = []

    for centre in centres:
        q_target = active_counts[centre.id]
        for pos in range(1, q_target + 1):
            farmer = farmers[(pos + centre.id) % len(farmers)]
            crop = sample_crops[(pos + centre.id) % len(sample_crops)]
            qty = round(random.Random(pos * 17 + centre.id).uniform(12.0, 48.0), 1)
            est = _estimate(centre, pos, crop, qty)
            status = "IN_PROCESS" if pos == 1 else ("CALLED" if pos == 2 else "WAITING")
            tok = Token(
                token_number=f"{centre.code}-{token_seq}",
                farmer_id=farmer.id,
                centre_id=centre.id,
                crop_type=crop,
                quantity_quintals=qty,
                slot_date=today_str,
                slot_window="10:00 AM - 12:00 PM",
                queue_position=pos,
                predicted_wait_minutes=est["predicted_wait_minutes"],
                delay_risk=est["delay_risk"],
                status=status,
                booked_at=now - timedelta(minutes=(q_target - pos + 1) * 4),
                called_at=(now - timedelta(minutes=8)) if status in ("CALLED", "IN_PROCESS") else None,
            )
            db.session.add(tok)
            created_tokens.append(tok)
            token_seq += 1

    # Add completed procurements & MSP payments for tracking history & analytics
    completed_specs = [
        (farmers[0], centres[0], "Wheat", 32.0, 31.6, "A", "SETTLED"),
        (farmers[1], centres[1], "Paddy", 44.0, 43.2, "A", "SETTLED"),
        (farmers[2], centres[2], "Soybean", 26.5, 25.8, "B", "INITIATED"),
        (farmers[3], centres[0], "Gram", 18.0, 17.9, "A", "SETTLED"),
        (farmers[4], centres[3], "Mustard", 22.0, 21.5, "A", "SETTLED"),
    ]
    for idx, (farmer, centre, crop, dec_q, w_q, grade, pay_status) in enumerate(completed_specs, start=1):
        tok = Token(
            token_number=f"{centre.code}-0{idx}",
            farmer_id=farmer.id,
            centre_id=centre.id,
            crop_type=crop,
            quantity_quintals=dec_q,
            slot_date=today_str,
            slot_window="08:00 AM - 10:00 AM",
            queue_position=0,
            predicted_wait_minutes=18.5,
            delay_risk="Low",
            status="COMPLETED",
            booked_at=now - timedelta(hours=3, minutes=idx * 10),
            called_at=now - timedelta(hours=2, minutes=40),
            completed_at=now - timedelta(hours=2, minutes=15),
        )
        db.session.add(tok)
        db.session.flush()

        msp_rate = Config.MSP_RATES.get(crop, 2400.0)
        total_amt = round(w_q * msp_rate, 2)
        proc = Procurement(
            token_id=tok.id,
            farmer_id=farmer.id,
            centre_id=centre.id,
            officer_name="A. Sharma (Mandi Inspector)",
            crop_type=crop,
            declared_qty_qtl=dec_q,
            weighed_qty_qtl=w_q,
            moisture_pct=11.2 if grade == "A" else 12.8,
            quality_grade=grade,
            msp_rate_per_qtl=msp_rate,
            total_amount=total_amt,
            verification_status="VERIFIED",
            verified_at=now - timedelta(hours=2, minutes=15),
        )
        db.session.add(proc)
        db.session.flush()

        pay = Payment(
            procurement_id=proc.id,
            farmer_id=farmer.id,
            amount=total_amt,
            payment_mode="DBT / NEFT",
            transaction_ref=f"MSP2026{centre.id}{idx:04d}",
            payment_status=pay_status,
            updated_at=now - timedelta(hours=1, minutes=30),
        )
        db.session.add(pay)

    # Seed recent historical logs for analytics dashboard
    rng = random.Random(42)
    for day_offset in range(7):
        for hr in [9, 11, 13, 15, 17]:
            for centre in centres:
                q_sz = rng.randint(4, 28)
                act_c = max(2, min(centre.total_counters, centre.active_counters + rng.randint(-1, 1)))
                wait_m = round(
                    max(6.0, (q_sz / act_c) * centre.avg_service_minutes * rng.uniform(0.88, 1.18)),
                    1,
                )
                risk = "High" if wait_m > 55 else ("Medium" if wait_m > 28 else "Low")
                db.session.add(
                    HistoricalQueueLog(
                        centre_id=centre.id,
                        recorded_at=now - timedelta(days=day_offset, hours=(18 - hr)),
                        hour_of_day=hr,
                        day_of_week=(now - timedelta(days=day_offset)).weekday(),
                        is_peak_season=centre.is_peak_season,
                        crop_type=rng.choice(sample_crops),
                        queue_size=q_sz,
                        active_counters=act_c,
                        centre_capacity=centre.daily_capacity,
                        avg_processing_time_min=centre.avg_service_minutes,
                        actual_wait_minutes=wait_m,
                        delay_risk_label=risk,
                    )
                )

    db.session.commit()
