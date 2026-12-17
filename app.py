"""SmartProcure Flask Application Server & REST API."""

from datetime import datetime, timezone
from pathlib import Path
from flask import Flask, jsonify, render_template, request
from sqlalchemy import func

from config import Config
from database import (
    Centre,
    Farmer,
    FarmerCrop,
    HistoricalQueueLog,
    Payment,
    Procurement,
    Token,
    db,
    utc_now
)
from ml.ml_engine import MLEngine
from seed_data import seed_database
from services.recommender import recommend_centres
from services.tts_service import build_voice_alert, synthesize_audio_file
from services.market_data import MarketDataService


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    db.init_app(app)
    ml_engine = MLEngine(Path(app.root_path))
    market_service = MarketDataService(Path(app.root_path))

    with app.app_context():
        db.create_all()
        ml_engine.ensure_loaded()
        if not app.config.get("SKIP_SEED", False):
            seed_database(predict_fn=ml_engine.predict)

    def recalculate_centre_queue(centre: Centre) -> None:
        """Re-number waiting tokens and refresh ML wait-time & delay-risk estimates."""
        active_tokens = (
            Token.query.filter(
                Token.centre_id == centre.id,
                Token.status.in_(["IN_PROCESS", "CALLED", "WAITING"]),
            )
            .order_by(Token.booked_at.asc(), Token.id.asc())
            .all()
        )
        now = utc_now()
        for idx, tok in enumerate(active_tokens, start=1):
            tok.queue_position = idx
            if tok.status == "IN_PROCESS":
                tok.predicted_wait_minutes = 4.0
                tok.delay_risk = "Low"
            else:
                pred = ml_engine.predict(
                    queue_size=max(0, idx - 1),
                    active_counters=centre.active_counters,
                    centre_capacity=centre.daily_capacity,
                    avg_processing_time_min=centre.avg_service_minutes,
                    quantity_quintals=tok.quantity_quintals,
                    hour_of_day=now.hour,
                    day_of_week=now.weekday(),
                    is_peak_season=centre.is_peak_season,
                    crop_type=tok.crop_type,
                )
                tok.predicted_wait_minutes = pred["predicted_wait_minutes"]
                tok.delay_risk = pred["delay_risk"]
        db.session.commit()

    # ------------------------------------------------------------------
    # Web Pages
    # ------------------------------------------------------------------
    @app.get("/")
    def index():
        return render_template(
            "index.html",
            msp_rates=Config.MSP_RATES,
            languages=Config.SUPPORTED_LANGUAGES,
            db_mode=app.config.get("DB_MODE", "sqlite"),
        )

    @app.get("/farmer")
    def farmer_portal():
        return render_template(
            "farmer.html",
            msp_rates=Config.MSP_RATES,
            languages=Config.SUPPORTED_LANGUAGES,
        )

    @app.get("/officer")
    def officer_dashboard():
        return render_template(
            "officer.html",
            msp_rates=Config.MSP_RATES,
            languages=Config.SUPPORTED_LANGUAGES,
        )

    @app.get("/analytics")
    def analytics_page():
        return render_template("analytics.html", msp_rates=Config.MSP_RATES)

    @app.get("/market")
    def market_page():
        return render_template("market.html")

    
    # ------------------------------------------------------------------
    # REST API: Agricultural Market Data
    # ------------------------------------------------------------------

    @app.get("/api/market/summary")
    def market_summary():
        try:
            return jsonify(market_service.get_summary())
        except FileNotFoundError as exc:
            return jsonify({"error": str(exc)}), 500
        except Exception as exc:
            return jsonify({"error": str(exc)}), 500

    @app.get("/api/market-data")
    def market_data():
        state = request.args.get("state")
        district = request.args.get("district")
        commodity = request.args.get("commodity")

        limit = request.args.get("limit", default=100, type=int)
        offset = request.args.get("offset", default=0, type=int)

        if limit is None or limit < 1 or limit > 500:
            return jsonify({
                "error": "limit must be between 1 and 500"
            }), 400

        if offset is None or offset < 0:
            return jsonify({
                "error": "offset must be zero or greater"
            }), 400

        try:
            result = market_service.get_market_data(
                state=state,
                district=district,
                commodity=commodity,
                limit=limit,
                offset=offset,
            )
            return jsonify(result)

        except FileNotFoundError as exc:
            return jsonify({"error": str(exc)}), 500
        except Exception as exc:
            return jsonify({"error": str(exc)}), 500

    @app.get("/api/market-data/commodity/<path:commodity>")
    def commodity_market_summary(commodity):
        try:
            result = market_service.get_commodity_summary(commodity)

            if result is None:
                return jsonify({
                    "error": "Commodity not found"
                }), 404

            return jsonify(result)

        except FileNotFoundError as exc:
            return jsonify({"error": str(exc)}), 500
        except Exception as exc:
            return jsonify({"error": str(exc)}), 500
    
    
    @app.get("/api/market/filter-options")
    def market_filter_options():
        try:
            state = request.args.get("state")
            return jsonify(
                market_service.get_filter_options(state=state)
            )
        except Exception as exc:
            return jsonify({"error": str(exc)}), 500
    @app.get("/api/market-data/compare/<path:commodity>")
    def compare_market_prices(commodity):
        try:
            result = market_service.get_market_comparison(commodity)

            if result is None:
                return jsonify({"error": "Commodity not found"}), 404

            return jsonify(result)

        except Exception as exc:
            return jsonify({"error": str(exc)}), 500

    
    # ------------------------------------------------------------------
    # REST API: Health & Metadata
    # ------------------------------------------------------------------
    @app.get("/api/health")
    def api_health():
        return jsonify(
            {
                "status": "ok",
                "service": "SmartProcure Core Server",
                "db_mode": app.config.get("DB_MODE", "sqlite"),
                "centres_count": Centre.query.count(),
                "farmers_count": Farmer.query.count(),
                "active_tokens": Token.query.filter(
                    Token.status.in_(["WAITING", "CALLED", "IN_PROCESS"])
                ).count(),
            }
        )

    # ------------------------------------------------------------------
    # REST API: Farmers
    # ------------------------------------------------------------------
    @app.get("/api/farmers")
    def list_farmers():
        farmers = Farmer.query.order_by(Farmer.id.desc()).all()
        return jsonify([f.to_dict() for f in farmers])

    
    @app.post("/api/farmers")
    def register_farmer():
        payload = request.get_json(silent=True) or {}

        required = ["name", "phone", "village", "district"]
        missing = [
            field for field in required
            if not str(payload.get(field, "")).strip()
        ]

        if missing:
            return jsonify({
                "error": f"Missing required fields: {', '.join(missing)}"
            }), 400

        phone = str(payload["phone"]).strip()

        existing = Farmer.query.filter_by(phone=phone).first()
        if existing:
            return jsonify({
                "farmer": existing.to_dict(),
                "existing": True
            }), 200

        crops = payload.get("crops", [])

        if not isinstance(crops, list):
            return jsonify({"error": "crops must be a list"}), 400

        try:
            farmer_count = Farmer.query.count() + 10426

            farmer = Farmer(
                name=str(payload["name"]).strip(),
                phone=phone,
                village=str(payload["village"]).strip(),
                district=str(payload["district"]).strip(),
                state=str(payload.get("state") or "Madhya Pradesh").strip(),
                preferred_language=str(
                    payload.get("preferred_language") or "hi"
                ).strip(),
                lat=float(payload.get("lat", 22.7196)),
                lng=float(payload.get("lng", 75.8577)),
                kisan_id=str(
                    payload.get("kisan_id") or f"KISAN-MP-{farmer_count}"
                ),
                full_address=str(
                    payload.get("full_address") or ""
                ).strip() or None,
                landholding_area=(
                    float(payload["landholding_area"])
                    if payload.get("landholding_area") not in (None, "")
                    else None
                ),
                landholding_unit=str(
                    payload.get("landholding_unit") or ""
                ).strip() or None,
                land_ownership_type=str(
                    payload.get("land_ownership_type") or ""
                ).strip() or None,
            )

            for crop in crops:
                if not isinstance(crop, dict):
                    raise ValueError("Each crop must be an object")

                crop_name = str(crop.get("crop_name") or "").strip()
                cultivated_area = crop.get("cultivated_area")

                if not crop_name or cultivated_area in (None, ""):
                    raise ValueError(
                        "Each crop requires crop_name and cultivated_area"
                    )

                area = float(cultivated_area)

                if area <= 0:
                    raise ValueError(
                        "Cultivated area must be greater than zero"
                    )

                farmer.crops.append(
                    FarmerCrop(
                        crop_name=crop_name,
                        cultivated_area=area,
                        area_unit=str(
                            crop.get("area_unit") or "acres"
                        ).strip()
                    )
                )

            db.session.add(farmer)
            db.session.commit()

            return jsonify({
                "farmer": farmer.to_dict(),
                "existing": False
            }), 201

        except (TypeError, ValueError) as exc:
            db.session.rollback()
            return jsonify({"error": str(exc)}), 400

        except Exception:
            db.session.rollback()
            raise


    # ------------------------------------------------------------------
    # REST API: Centres & Smart Recommendation
    # ------------------------------------------------------------------
    @app.get("/api/centres")
    def list_centres():
        centres = Centre.query.order_by(Centre.id.asc()).all()
        now = utc_now()
        enriched = []
        for centre in centres:
            q_size = centre.active_queue_count()
            pred = ml_engine.predict(
                queue_size=q_size,
                active_counters=centre.active_counters,
                centre_capacity=centre.daily_capacity,
                avg_processing_time_min=centre.avg_service_minutes,
                hour_of_day=now.hour,
                day_of_week=now.weekday(),
                is_peak_season=centre.is_peak_season,
            )
            item = centre.to_dict()
            item.update(pred)
            enriched.append(item)
        return jsonify(enriched)

    @app.patch("/api/centres/<int:centre_id>/counters")
    def update_centre_counters(centre_id: int):
        centre = db.session.get(Centre, centre_id)
        if not centre:
            return jsonify({"error": "Centre not found"}), 404
        payload = request.get_json(silent=True) or {}
        if "active_counters" in payload:
            val = int(payload["active_counters"])
            centre.active_counters = max(1, min(centre.total_counters, val))
        if "is_peak_season" in payload:
            centre.is_peak_season = bool(payload["is_peak_season"])
        db.session.commit()
        recalculate_centre_queue(centre)
        return jsonify({"centre": centre.to_dict()})

    @app.post("/api/recommend")
    def api_recommend_centre():
        payload = request.get_json(silent=True) or {}
        farmer_lat = float(payload.get("lat", 22.75))
        farmer_lng = float(payload.get("lng", 75.86))
        crop_type = str(payload.get("crop_type", "Wheat")).strip()
        quantity_quintals = float(payload.get("quantity_quintals", 20.0))
        lang = str(payload.get("language", "hi"))
        farmer_name = str(payload.get("farmer_name", "Farmer"))

        centres = Centre.query.all()
        ranked = recommend_centres(
            centres,
            ml_engine,
            farmer_lat=farmer_lat,
            farmer_lng=farmer_lng,
            crop_type=crop_type,
            quantity_quintals=quantity_quintals,
        )

        voice = None
        if ranked:
            top = ranked[0]
            voice = build_voice_alert(
                event="recommendation",
                lang=lang,
                farmer_name=farmer_name,
                centre_name=top["name"],
                wait_minutes=top["predicted_wait_minutes"],
                delay_risk=top["delay_risk"],
            )

        return jsonify({"recommendations": ranked, "voice_alert": voice})

    # ------------------------------------------------------------------
    # REST API: Virtual Queue, Tokens & Officer Procurement Workflow
    # ------------------------------------------------------------------
    @app.get("/api/tokens")
    def list_tokens():
        centre_id = request.args.get("centre_id", type=int)
        farmer_id = request.args.get("farmer_id", type=int)
        status = request.args.get("status")

        query = Token.query
        if centre_id:
            query = query.filter(Token.centre_id == centre_id)
        if farmer_id:
            query = query.filter(Token.farmer_id == farmer_id)
        if status:
            query = query.filter(Token.status == status)

        tokens = query.order_by(Token.booked_at.desc(), Token.id.desc()).all()
        return jsonify([t.to_dict() for t in tokens])

    @app.get("/api/tokens/<string:token_number>")
    def get_token_by_number(token_number: str):
        tok = Token.query.filter_by(token_number=token_number.strip()).first()
        if not tok:
            return jsonify({"error": "Token not found"}), 404
        return jsonify(tok.to_dict())

    @app.post("/api/tokens")
    def book_token():
        payload = request.get_json(silent=True) or {}
        farmer_id = payload.get("farmer_id")
        centre_id = payload.get("centre_id")
        crop_type = str(payload.get("crop_type", "Wheat")).strip()
        quantity_quintals = float(payload.get("quantity_quintals", 15.0))
        slot_date = str(payload.get("slot_date") or datetime.now(timezone.utc).strftime("%Y-%m-%d"))
        slot_window = str(payload.get("slot_window") or "10:00 AM - 12:00 PM")

        farmer = db.session.get(Farmer, farmer_id) if farmer_id else None
        centre = db.session.get(Centre, centre_id) if centre_id else None
        if not farmer or not centre:
            return jsonify({"error": "Valid farmer_id and centre_id are required"}), 400
        if quantity_quintals <= 0:
            return jsonify({"error": "quantity_quintals must be positive"}), 400

        current_active = centre.active_queue_count()
        queue_pos = current_active + 1
        now = utc_now()

        pred = ml_engine.predict(
            queue_size=current_active,
            active_counters=centre.active_counters,
            centre_capacity=centre.daily_capacity,
            avg_processing_time_min=centre.avg_service_minutes,
            quantity_quintals=quantity_quintals,
            hour_of_day=now.hour,
            day_of_week=now.weekday(),
            is_peak_season=centre.is_peak_season,
            crop_type=crop_type,
        )

        seq = (db.session.query(func.max(Token.id)).scalar() or 0) + 101
        token_number = f"{centre.code}-{seq}"

        token = Token(
            token_number=token_number,
            farmer_id=farmer.id,
            centre_id=centre.id,
            crop_type=crop_type,
            quantity_quintals=quantity_quintals,
            slot_date=slot_date,
            slot_window=slot_window,
            queue_position=queue_pos,
            predicted_wait_minutes=pred["predicted_wait_minutes"],
            delay_risk=pred["delay_risk"],
            status="WAITING",
        )
        db.session.add(token)
        db.session.commit()

        voice = build_voice_alert(
            event="token_status",
            lang=farmer.preferred_language,
            farmer_name=farmer.name,
            token_number=token.token_number,
            centre_name=centre.name,
            queue_position=token.queue_position,
            wait_minutes=token.predicted_wait_minutes,
            delay_risk=token.delay_risk,
        )
        return jsonify({"token": token.to_dict(), "voice_alert": voice}), 201

    @app.post("/api/tokens/<int:token_id>/call")
    def call_token(token_id: int):
        token = db.session.get(Token, token_id)
        if not token:
            return jsonify({"error": "Token not found"}), 404
        token.status = "CALLED"
        token.called_at = utc_now()
        db.session.commit()
        return jsonify({"token": token.to_dict()})

    @app.post("/api/tokens/<int:token_id>/process")
    def process_token(token_id: int):
        token = db.session.get(Token, token_id)
        if not token:
            return jsonify({"error": "Token not found"}), 404
        token.status = "IN_PROCESS"
        if not token.called_at:
            token.called_at = utc_now()
        db.session.commit()
        return jsonify({"token": token.to_dict()})

    @app.post("/api/tokens/<int:token_id>/cancel")
    def cancel_token(token_id: int):
        token = db.session.get(Token, token_id)
        if not token:
            return jsonify({"error": "Token not found"}), 404
        token.status = "CANCELLED"
        token.queue_position = 0
        db.session.commit()
        recalculate_centre_queue(token.centre)
        return jsonify({"token": token.to_dict()})

    @app.post("/api/tokens/<int:token_id>/verify-procure")
    def verify_and_procure(token_id: int):
        token = db.session.get(Token, token_id)
        if not token:
            return jsonify({"error": "Token not found"}), 404
        if token.procurement is not None:
            return jsonify({"error": "Procurement already recorded for this token"}), 409

        payload = request.get_json(silent=True) or {}
        weighed_qty = float(payload.get("weighed_qty_qtl", token.quantity_quintals))
        moisture_pct = float(payload.get("moisture_pct", 11.4))
        quality_grade = str(payload.get("quality_grade", "A")).strip().upper()
        officer_name = str(payload.get("officer_name", "Mandi Officer")).strip()
        payment_mode = str(payload.get("payment_mode", "DBT / NEFT")).strip()

        base_msp = Config.MSP_RATES.get(token.crop_type, 2400.0)
        grade_multiplier = {"A": 1.0, "B": 0.96, "C": 0.90, "REJECTED": 0.0}.get(quality_grade, 1.0)
        effective_msp = round(base_msp * grade_multiplier, 2)
        total_amount = round(weighed_qty * effective_msp, 2)

        now = utc_now()
        token.status = "COMPLETED"
        token.completed_at = now
        token.queue_position = 0

        proc = Procurement(
            token_id=token.id,
            farmer_id=token.farmer_id,
            centre_id=token.centre_id,
            officer_name=officer_name,
            crop_type=token.crop_type,
            declared_qty_qtl=token.quantity_quintals,
            weighed_qty_qtl=weighed_qty,
            moisture_pct=moisture_pct,
            quality_grade=quality_grade,
            msp_rate_per_qtl=effective_msp,
            total_amount=total_amount,
            verification_status="REJECTED" if quality_grade == "REJECTED" else "VERIFIED",
            verified_at=now,
        )
        db.session.add(proc)
        db.session.flush()

        pay_status = "CANCELLED" if quality_grade == "REJECTED" else str(
            payload.get("payment_status", "INITIATED")
        ).upper()
        payment = Payment(
            procurement_id=proc.id,
            farmer_id=token.farmer_id,
            amount=total_amount,
            payment_mode=payment_mode,
            transaction_ref=f"MSP{now.strftime('%Y%m%d')}{proc.id:04d}",
            payment_status=pay_status,
            updated_at=now,
        )
        db.session.add(payment)

        # Log into historical_queue_logs for continuous ML data collection
        actual_wait = max(
            5.0,
            round((now - token.booked_at).total_seconds() / 60.0, 1)
            if token.booked_at
            else token.predicted_wait_minutes,
        )
        db.session.add(
            HistoricalQueueLog(
                centre_id=token.centre_id,
                recorded_at=now,
                hour_of_day=now.hour,
                day_of_week=now.weekday(),
                is_peak_season=token.centre.is_peak_season,
                crop_type=token.crop_type,
                queue_size=max(0, token.centre.active_queue_count()),
                active_counters=token.centre.active_counters,
                centre_capacity=token.centre.daily_capacity,
                avg_processing_time_min=token.centre.avg_service_minutes,
                actual_wait_minutes=actual_wait,
                delay_risk_label=token.delay_risk,
            )
        )

        db.session.commit()
        recalculate_centre_queue(token.centre)

        voice = build_voice_alert(
            event="payment",
            lang=token.farmer.preferred_language,
            farmer_name=token.farmer.name,
            token_number=token.token_number,
            amount=total_amount,
            payment_status=payment.payment_status,
        )
        return jsonify({"token": token.to_dict(), "voice_alert": voice}), 201

    @app.post("/api/payments/<int:payment_id>/settle")
    def settle_payment(payment_id: int):
        payment = db.session.get(Payment, payment_id)
        if not payment:
            return jsonify({"error": "Payment not found"}), 404
        payment.payment_status = "SETTLED"
        payment.updated_at = utc_now()
        db.session.commit()
        tok = payment.procurement.token
        voice = build_voice_alert(
            event="payment",
            lang=payment.farmer.preferred_language,
            farmer_name=payment.farmer.name,
            token_number=tok.token_number,
            amount=payment.amount,
            payment_status="SETTLED",
        )
        return jsonify({"payment": payment.to_dict(), "voice_alert": voice})

    # ------------------------------------------------------------------
    # REST API: ML & Analytics
    # ------------------------------------------------------------------
    @app.get("/api/ml/metrics")
    def get_ml_metrics():
        return jsonify(ml_engine.get_metrics())

    @app.post("/api/ml/predict")
    def ml_predict():
        payload = request.get_json(silent=True) or {}
        now = utc_now()
        result = ml_engine.predict(
            queue_size=int(payload.get("queue_size", 10)),
            active_counters=int(payload.get("active_counters", 4)),
            centre_capacity=int(payload.get("centre_capacity", 120)),
            avg_processing_time_min=float(payload.get("avg_processing_time_min", 12.0)),
            quantity_quintals=float(payload.get("quantity_quintals", 20.0)),
            hour_of_day=int(payload.get("hour_of_day", now.hour)),
            day_of_week=int(payload.get("day_of_week", now.weekday())),
            is_peak_season=bool(payload.get("is_peak_season", True)),
            crop_type=str(payload.get("crop_type", "Wheat")),
        )
        return jsonify(result)

    @app.post("/api/ml/retrain")
    def ml_retrain():
        metrics = ml_engine.retrain()
        return jsonify({"status": "retrained", "metrics": metrics})

    @app.get("/api/analytics/summary")
    def analytics_summary():
        centres = Centre.query.order_by(Centre.id.asc()).all()
        now = utc_now()

        centre_stats = []
        risk_counts = {"Low": 0, "Medium": 0, "High": 0}
        for c in centres:
            q_sz = c.active_queue_count()
            pred = ml_engine.predict(
                queue_size=q_sz,
                active_counters=c.active_counters,
                centre_capacity=c.daily_capacity,
                avg_processing_time_min=c.avg_service_minutes,
                hour_of_day=now.hour,
                day_of_week=now.weekday(),
                is_peak_season=c.is_peak_season,
            )
            risk_counts[pred["delay_risk"]] = risk_counts.get(pred["delay_risk"], 0) + 1
            centre_stats.append(
                {
                    "code": c.code,
                    "name": c.name,
                    "district": c.district,
                    "queue_size": q_sz,
                    "active_counters": c.active_counters,
                    "daily_capacity": c.daily_capacity,
                    "predicted_wait_minutes": pred["predicted_wait_minutes"],
                    "delay_risk": pred["delay_risk"],
                    "utilization_pct": pred["utilization_pct"],
                }
            )

        procurements = Procurement.query.all()
        crop_totals = {}
        total_quintals = 0.0
        total_msp_inr = 0.0
        for p in procurements:
            total_quintals += p.weighed_qty_qtl
            total_msp_inr += p.total_amount
            crop_totals[p.crop_type] = round(crop_totals.get(p.crop_type, 0.0) + p.weighed_qty_qtl, 2)

        payment_breakdown = {"PENDING": 0, "INITIATED": 0, "SETTLED": 0, "CANCELLED": 0}
        for pay in Payment.query.all():
            payment_breakdown[pay.payment_status] = payment_breakdown.get(pay.payment_status, 0) + 1

        hourly_logs = (
            db.session.query(
                HistoricalQueueLog.hour_of_day,
                func.avg(HistoricalQueueLog.actual_wait_minutes),
                func.avg(HistoricalQueueLog.queue_size),
            )
            .group_by(HistoricalQueueLog.hour_of_day)
            .order_by(HistoricalQueueLog.hour_of_day.asc())
            .all()
        )
        hourly_trend = [
            {
                "hour": f"{int(h):02d}:00",
                "avg_wait_minutes": round(float(w), 1),
                "avg_queue_size": round(float(q), 1),
            }
            for h, w, q in hourly_logs
        ]

        return jsonify(
            {
                "kpis": {
                    "total_centres": len(centres),
                    "total_farmers": Farmer.query.count(),
                    "active_queue_total": sum(cs["queue_size"] for cs in centre_stats),
                    "completed_procurements": len(procurements),
                    "total_quintals_procured": round(total_quintals, 1),
                    "total_msp_disbursed_inr": round(total_msp_inr, 2),
                },
                "centre_stats": centre_stats,
                "risk_counts": risk_counts,
                "crop_totals": crop_totals,
                "payment_breakdown": payment_breakdown,
                "hourly_trend": hourly_trend,
                "ml_metrics": ml_engine.get_metrics(),
            }
        )

    # ------------------------------------------------------------------
    # REST API: Multilingual Voice Assistance (TTS)
    # ------------------------------------------------------------------
    @app.post("/api/tts/alert-text")
    def tts_alert_text():
        payload = request.get_json(silent=True) or {}
        alert = build_voice_alert(
            event=str(payload.get("event", "token_status")),
            lang=str(payload.get("language", "hi")),
            farmer_name=str(payload.get("farmer_name", "")),
            token_number=str(payload.get("token_number", "")),
            centre_name=str(payload.get("centre_name", "")),
            queue_position=int(payload.get("queue_position", 1)),
            wait_minutes=float(payload.get("wait_minutes", 15.0)),
            delay_risk=str(payload.get("delay_risk", "Low")),
            amount=float(payload.get("amount", 0.0)),
            payment_status=str(payload.get("payment_status", "INITIATED")),
        )
        return jsonify(alert)

    @app.post("/api/tts")
    def api_tts():
        payload = request.get_json(silent=True) or {}
        text = str(payload.get("text", "")).strip()
        lang = str(payload.get("language", "hi")).strip()
        if not text:
            return jsonify({"error": "text is required"}), 400

        audio_url = synthesize_audio_file(text, lang, Path(app.config["TTS_CACHE_DIR"]))
        speech_code = Config.SUPPORTED_LANGUAGES.get(lang, Config.SUPPORTED_LANGUAGES["hi"])["speech_code"]
        return jsonify(
            {
                "language": lang,
                "speech_code": speech_code,
                "text": text,
                "audio_url": audio_url,
                "mode": "gtts_audio" if audio_url else "browser_speech",
            }
        )

    return app


app = create_app()

if __name__ == "__main__":
    import os

    port = int(os.getenv("PORT", 5000))
    debug = os.getenv("FLASK_DEBUG", "true").lower() == "true"
    app.run(host="0.0.0.0", port=port, debug=debug)
