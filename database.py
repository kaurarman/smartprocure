"""SQLAlchemy ORM models matching the SmartProcure MySQL/SQLite schema."""

from datetime import datetime, timezone
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def utc_now() -> datetime:
    """Return timezone-naive UTC datetime compatible with SQLite and MySQL."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Farmer(db.Model):
    __tablename__ = "farmers"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(20), nullable=False, unique=True)
    village = db.Column(db.String(120), nullable=False)
    district = db.Column(db.String(120), nullable=False)
    state = db.Column(db.String(80), nullable=False, default="Madhya Pradesh")
    preferred_language = db.Column(db.String(10), nullable=False, default="hi")
    lat = db.Column(db.Float, nullable=False)
    lng = db.Column(db.Float, nullable=False)
    kisan_id = db.Column(db.String(40), nullable=False, unique=True)
    full_address = db.Column(db.Text, nullable=True)
    landholding_area = db.Column(db.Float, nullable=True)
    landholding_unit = db.Column(db.String(20), nullable=True)
    land_ownership_type = db.Column(db.String(40), nullable=True)

    crops = db.relationship(
        "FarmerCrop",
        back_populates="farmer",
        cascade="all, delete-orphan"
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    tokens = db.relationship("Token", back_populates="farmer", cascade="all, delete-orphan")
    procurements = db.relationship("Procurement", back_populates="farmer", cascade="all, delete-orphan")
    payments = db.relationship("Payment", back_populates="farmer", cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "phone": self.phone,
            "village": self.village,
            "district": self.district,
            "state": self.state,
            "preferred_language": self.preferred_language,
            "lat": self.lat,
            "lng": self.lng,
            "kisan_id": self.kisan_id,
            "full_address": self.full_address,
            "landholding_area": self.landholding_area,
            "landholding_unit": self.landholding_unit,
            "land_ownership_type": self.land_ownership_type,
            "crops": [crop.to_dict() for crop in self.crops],
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
class FarmerCrop(db.Model):
    __tablename__ = "farmer_crops"

    id = db.Column(db.Integer, primary_key=True)
    farmer_id = db.Column(
        db.Integer,
        db.ForeignKey("farmers.id"),
        nullable=False
    )
    crop_name = db.Column(db.String(100), nullable=False)
    cultivated_area = db.Column(db.Float, nullable=False)
    area_unit = db.Column(db.String(20), nullable=False, default="acres")

    farmer = db.relationship("Farmer", back_populates="crops")

    def to_dict(self):
        return {
            "id": self.id,
            "crop_name": self.crop_name,
            "cultivated_area": self.cultivated_area,
            "area_unit": self.area_unit
        }

class Centre(db.Model):
    __tablename__ = "centres"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), nullable=False, unique=True)
    name = db.Column(db.String(160), nullable=False)
    district = db.Column(db.String(120), nullable=False)
    state = db.Column(db.String(80), nullable=False, default="Madhya Pradesh")
    lat = db.Column(db.Float, nullable=False)
    lng = db.Column(db.Float, nullable=False)
    total_counters = db.Column(db.Integer, nullable=False, default=6)
    active_counters = db.Column(db.Integer, nullable=False, default=4)
    daily_capacity = db.Column(db.Integer, nullable=False, default=120)
    avg_service_minutes = db.Column(db.Float, nullable=False, default=12.0)
    is_peak_season = db.Column(db.Boolean, nullable=False, default=True)
    supported_crops = db.Column(db.String(255), nullable=False, default="Wheat,Paddy,Soybean,Gram,Mustard")

    tokens = db.relationship("Token", back_populates="centre", cascade="all, delete-orphan")
    procurements = db.relationship("Procurement", back_populates="centre", cascade="all, delete-orphan")
    historical_logs = db.relationship("HistoricalQueueLog", back_populates="centre", cascade="all, delete-orphan")

    def active_queue_count(self) -> int:
        return sum(1 for t in self.tokens if t.status in ("WAITING", "CALLED", "IN_PROCESS"))

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "district": self.district,
            "state": self.state,
            "lat": self.lat,
            "lng": self.lng,
            "total_counters": self.total_counters,
            "active_counters": self.active_counters,
            "daily_capacity": self.daily_capacity,
            "avg_service_minutes": self.avg_service_minutes,
            "is_peak_season": self.is_peak_season,
            "supported_crops": [c.strip() for c in self.supported_crops.split(",") if c.strip()],
            "active_queue_size": self.active_queue_count(),
        }


class Token(db.Model):
    __tablename__ = "tokens"

    id = db.Column(db.Integer, primary_key=True)
    token_number = db.Column(db.String(32), nullable=False, unique=True)
    farmer_id = db.Column(db.Integer, db.ForeignKey("farmers.id"), nullable=False)
    centre_id = db.Column(db.Integer, db.ForeignKey("centres.id"), nullable=False)
    crop_type = db.Column(db.String(60), nullable=False)
    quantity_quintals = db.Column(db.Float, nullable=False)
    slot_date = db.Column(db.String(20), nullable=False)
    slot_window = db.Column(db.String(40), nullable=False)
    queue_position = db.Column(db.Integer, nullable=False)
    predicted_wait_minutes = db.Column(db.Float, nullable=False)
    delay_risk = db.Column(db.String(20), nullable=False)
    status = db.Column(db.String(30), nullable=False, default="WAITING")
    booked_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    called_at = db.Column(db.DateTime, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)

    farmer = db.relationship("Farmer", back_populates="tokens")
    centre = db.relationship("Centre", back_populates="tokens")
    procurement = db.relationship("Procurement", back_populates="token", uselist=False, cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        proc = self.procurement
        pay = proc.payment if proc else None
        return {
            "id": self.id,
            "token_number": self.token_number,
            "farmer_id": self.farmer_id,
            "farmer_name": self.farmer.name if self.farmer else None,
            "farmer_phone": self.farmer.phone if self.farmer else None,
            "farmer_village": self.farmer.village if self.farmer else None,
            "preferred_language": self.farmer.preferred_language if self.farmer else "hi",
            "centre_id": self.centre_id,
            "centre_name": self.centre.name if self.centre else None,
            "centre_code": self.centre.code if self.centre else None,
            "crop_type": self.crop_type,
            "quantity_quintals": self.quantity_quintals,
            "slot_date": self.slot_date,
            "slot_window": self.slot_window,
            "queue_position": self.queue_position,
            "predicted_wait_minutes": round(self.predicted_wait_minutes, 1),
            "delay_risk": self.delay_risk,
            "status": self.status,
            "booked_at": self.booked_at.isoformat() if self.booked_at else None,
            "called_at": self.called_at.isoformat() if self.called_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "procurement": proc.to_dict() if proc else None,
            "payment": pay.to_dict() if pay else None,
        }


class Procurement(db.Model):
    __tablename__ = "procurements"

    id = db.Column(db.Integer, primary_key=True)
    token_id = db.Column(db.Integer, db.ForeignKey("tokens.id"), nullable=False, unique=True)
    farmer_id = db.Column(db.Integer, db.ForeignKey("farmers.id"), nullable=False)
    centre_id = db.Column(db.Integer, db.ForeignKey("centres.id"), nullable=False)
    officer_name = db.Column(db.String(120), nullable=False, default="Officer Portal")
    crop_type = db.Column(db.String(60), nullable=False)
    declared_qty_qtl = db.Column(db.Float, nullable=False)
    weighed_qty_qtl = db.Column(db.Float, nullable=False)
    moisture_pct = db.Column(db.Float, nullable=False, default=11.5)
    quality_grade = db.Column(db.String(20), nullable=False, default="A")
    msp_rate_per_qtl = db.Column(db.Float, nullable=False)
    total_amount = db.Column(db.Float, nullable=False)
    verification_status = db.Column(db.String(30), nullable=False, default="VERIFIED")
    verified_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    token = db.relationship("Token", back_populates="procurement")
    farmer = db.relationship("Farmer", back_populates="procurements")
    centre = db.relationship("Centre", back_populates="procurements")
    payment = db.relationship("Payment", back_populates="procurement", uselist=False, cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "token_id": self.token_id,
            "farmer_id": self.farmer_id,
            "centre_id": self.centre_id,
            "officer_name": self.officer_name,
            "crop_type": self.crop_type,
            "declared_qty_qtl": self.declared_qty_qtl,
            "weighed_qty_qtl": self.weighed_qty_qtl,
            "moisture_pct": self.moisture_pct,
            "quality_grade": self.quality_grade,
            "msp_rate_per_qtl": self.msp_rate_per_qtl,
            "total_amount": round(self.total_amount, 2),
            "verification_status": self.verification_status,
            "verified_at": self.verified_at.isoformat() if self.verified_at else None,
        }


class Payment(db.Model):
    __tablename__ = "payments"

    id = db.Column(db.Integer, primary_key=True)
    procurement_id = db.Column(db.Integer, db.ForeignKey("procurements.id"), nullable=False, unique=True)
    farmer_id = db.Column(db.Integer, db.ForeignKey("farmers.id"), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    payment_mode = db.Column(db.String(40), nullable=False, default="DBT / NEFT")
    transaction_ref = db.Column(db.String(64), nullable=False)
    payment_status = db.Column(db.String(30), nullable=False, default="INITIATED")
    updated_at = db.Column(db.DateTime, nullable=False, default=utc_now, onupdate=utc_now)

    procurement = db.relationship("Procurement", back_populates="payment")
    farmer = db.relationship("Farmer", back_populates="payments")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "procurement_id": self.procurement_id,
            "farmer_id": self.farmer_id,
            "amount": round(self.amount, 2),
            "payment_mode": self.payment_mode,
            "transaction_ref": self.transaction_ref,
            "payment_status": self.payment_status,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class HistoricalQueueLog(db.Model):
    __tablename__ = "historical_queue_logs"

    id = db.Column(db.Integer, primary_key=True)
    centre_id = db.Column(db.Integer, db.ForeignKey("centres.id"), nullable=False)
    recorded_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    hour_of_day = db.Column(db.Integer, nullable=False)
    day_of_week = db.Column(db.Integer, nullable=False)
    is_peak_season = db.Column(db.Boolean, nullable=False, default=True)
    crop_type = db.Column(db.String(60), nullable=False)
    queue_size = db.Column(db.Integer, nullable=False)
    active_counters = db.Column(db.Integer, nullable=False)
    centre_capacity = db.Column(db.Integer, nullable=False)
    avg_processing_time_min = db.Column(db.Float, nullable=False)
    actual_wait_minutes = db.Column(db.Float, nullable=False)
    delay_risk_label = db.Column(db.String(20), nullable=False)

    centre = db.relationship("Centre", back_populates="historical_logs")
