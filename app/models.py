from __future__ import annotations

import json
import secrets
from datetime import datetime, timezone

from app.extensions import db


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def generate_booking_code(target_date: datetime | None = None) -> str:
    """Generate human-friendly unique code like CL-20261219-7K4M."""
    alphabet = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
    dt = target_date or utcnow()
    suffix = "".join(secrets.choice(alphabet) for _ in range(4))
    return f"CL-{dt.strftime('%Y%m%d')}-{suffix}"


class ServicePlan(db.Model):
    __tablename__ = "service_plans"

    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(64), unique=True, nullable=False, index=True)
    name = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(64), nullable=False)
    badge = db.Column(db.String(40), nullable=True)
    base_price = db.Column(db.Integer, nullable=False)
    base_hours = db.Column(db.Numeric(4, 1), nullable=False)
    description = db.Column(db.Text, nullable=False)
    highlights_json = db.Column(db.Text, nullable=False, default="[]")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    sort_order = db.Column(db.Integer, nullable=False, default=0)

    @property
    def highlights(self) -> list[str]:
        try:
            data = json.loads(self.highlights_json)
            return data if isinstance(data, list) else []
        except (TypeError, ValueError):
            return []

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "slug": self.slug,
            "name": self.name,
            "category": self.category,
            "badge": self.badge,
            "base_price": self.base_price,
            "base_hours": float(self.base_hours),
            "description": self.description,
            "highlights": self.highlights,
        }


class SizeTier(db.Model):
    __tablename__ = "size_tiers"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(40), unique=True, nullable=False)
    label = db.Column(db.String(80), nullable=False)
    description = db.Column(db.String(120), nullable=True)
    extra_price = db.Column(db.Integer, nullable=False, default=0)
    extra_hours = db.Column(db.Numeric(4, 1), nullable=False, default=0)
    sort_order = db.Column(db.Integer, nullable=False, default=0)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "code": self.code,
            "label": self.label,
            "description": self.description,
            "extra_price": self.extra_price,
            "extra_hours": float(self.extra_hours),
        }


class AddonItem(db.Model):
    __tablename__ = "addon_items"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(40), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(160), nullable=True)
    price = db.Column(db.Integer, nullable=False)
    extra_hours = db.Column(db.Numeric(4, 1), nullable=False, default=0)
    unit_label = db.Column(db.String(32), nullable=False, default="項")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    sort_order = db.Column(db.Integer, nullable=False, default=0)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "description": self.description,
            "price": self.price,
            "extra_hours": float(self.extra_hours),
            "unit_label": self.unit_label,
        }


class ServiceArea(db.Model):
    __tablename__ = "service_areas"
    __table_args__ = (
        db.UniqueConstraint("city", "district", name="uq_service_area_city_district"),
    )

    id = db.Column(db.Integer, primary_key=True)
    city = db.Column(db.String(32), nullable=False, index=True)
    district = db.Column(db.String(32), nullable=False)
    travel_fee = db.Column(db.Integer, nullable=False, default=0)
    is_served = db.Column(db.Boolean, nullable=False, default=True)
    note = db.Column(db.String(160), nullable=True)
    sort_order = db.Column(db.Integer, nullable=False, default=0)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "city": self.city,
            "district": self.district,
            "travel_fee": self.travel_fee,
            "is_served": self.is_served,
            "note": self.note or "",
        }


class FAQItem(db.Model):
    __tablename__ = "faqs"

    id = db.Column(db.Integer, primary_key=True)
    category = db.Column(db.String(40), nullable=False, index=True)
    question = db.Column(db.String(200), nullable=False)
    answer = db.Column(db.Text, nullable=False)
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    is_active = db.Column(db.Boolean, nullable=False, default=True)


class Booking(db.Model):
    __tablename__ = "bookings"

    STATUS_PENDING = "pending"
    STATUS_CONFIRMED = "confirmed"
    STATUS_COMPLETED = "completed"
    STATUS_CANCELLED = "cancelled"

    STATUS_LABELS = {
        STATUS_PENDING: "待確認",
        STATUS_CONFIRMED: "已確認",
        STATUS_COMPLETED: "已完工",
        STATUS_CANCELLED: "已取消",
    }

    TIME_SLOT_LABELS = {
        "morning": "上午時段（09:00 – 12:00）",
        "afternoon": "下午時段（13:30 – 16:30）",
        "evening": "晚間時段（17:30 – 20:30）",
    }

    id = db.Column(db.Integer, primary_key=True)
    booking_code = db.Column(db.String(24), unique=True, nullable=False, index=True)

    plan_id = db.Column(db.Integer, db.ForeignKey("service_plans.id"), nullable=False)
    size_tier_id = db.Column(db.Integer, db.ForeignKey("size_tiers.id"), nullable=False)
    area_id = db.Column(db.Integer, db.ForeignKey("service_areas.id"), nullable=True)

    # Immutable snapshots at booking time
    plan_name_snapshot = db.Column(db.String(100), nullable=False)
    size_label_snapshot = db.Column(db.String(80), nullable=False)
    base_price_snapshot = db.Column(db.Integer, nullable=False)
    size_extra_price_snapshot = db.Column(db.Integer, nullable=False, default=0)
    addons_total_snapshot = db.Column(db.Integer, nullable=False, default=0)
    addons_snapshot_json = db.Column(db.Text, nullable=False, default="[]")

    preferred_date = db.Column(db.Date, nullable=False, index=True)
    time_slot = db.Column(db.String(20), nullable=False)

    city = db.Column(db.String(32), nullable=False)
    district = db.Column(db.String(32), nullable=False)
    address = db.Column(db.String(240), nullable=False)

    travel_fee = db.Column(db.Integer, nullable=False, default=0)
    estimated_price = db.Column(db.Integer, nullable=False)
    estimated_hours = db.Column(db.Numeric(4, 1), nullable=False)

    customer_name = db.Column(db.String(80), nullable=False)
    customer_phone = db.Column(db.String(20), nullable=False)
    customer_phone_last4 = db.Column(db.String(4), nullable=False, index=True)
    customer_email = db.Column(db.String(120), nullable=True)
    notes = db.Column(db.Text, nullable=True)

    status = db.Column(db.String(20), nullable=False, default=STATUS_PENDING, index=True)
    admin_note = db.Column(db.Text, nullable=True)

    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    plan = db.relationship("ServicePlan", lazy="joined")
    size_tier = db.relationship("SizeTier", lazy="joined")

    @property
    def addons_snapshot(self) -> list[dict]:
        try:
            data = json.loads(self.addons_snapshot_json)
            return data if isinstance(data, list) else []
        except (TypeError, ValueError):
            return []

    @property
    def status_label(self) -> str:
        return self.STATUS_LABELS.get(self.status, self.status)

    @property
    def time_slot_label(self) -> str:
        return self.TIME_SLOT_LABELS.get(self.time_slot, self.time_slot)

    @property
    def masked_name(self) -> str:
        name = (self.customer_name or "").strip()
        if len(name) <= 1:
            return name
        return name[0] + "＊" * (len(name) - 1)

    @property
    def masked_phone(self) -> str:
        phone = (self.customer_phone or "").strip()
        if len(phone) <= 4:
            return "****"
        return phone[:2] + "****" + phone[-4:]

    @property
    def masked_address(self) -> str:
        addr = (self.address or "").strip()
        if len(addr) <= 6:
            return f"{self.city}{self.district}（已隱藏詳細門牌）"
        return f"{self.city}{self.district}{addr[:4]}＊＊＊＊"
