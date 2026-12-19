from __future__ import annotations

from datetime import date, timedelta

import pytest

from app import create_app
from app.config import TestConfig, normalize_database_url
from app.extensions import db
from app.models import AddonItem, Booking, ServiceArea, ServicePlan, SizeTier
from app.seed import seed_all


@pytest.fixture()
def app():
    application = create_app(TestConfig)
    with application.app_context():
        db.create_all()
        seed_all()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def test_normalize_database_url():
    raw = "postgres://user:pass@ep-demo.neon.tech/neondb?sslmode=require"
    assert (
        normalize_database_url(raw)
        == "postgresql+psycopg://user:pass@ep-demo.neon.tech/neondb?sslmode=require"
    )
    assert (
        normalize_database_url("postgresql://user:pass@host/db")
        == "postgresql+psycopg://user:pass@host/db"
    )


def test_public_pages_render(client):
    for path in ("/", "/pricing", "/areas", "/faq", "/booking", "/lookup", "/health"):
        resp = client.get(path)
        assert resp.status_code == 200, f"Expected 200 on {path}, got {resp.status_code}"


def test_areas_filter_and_api(client):
    resp = client.get("/areas?city=台北市")
    assert resp.status_code == 200
    assert "大安區" in resp.get_data(as_text=True)

    api_resp = client.get("/api/areas?city=新北市")
    assert api_resp.status_code == 200
    payload = api_resp.get_json()
    assert len(payload["areas"]) > 0
    assert all(a["city"] == "新北市" for a in payload["areas"])


def test_estimate_api_authoritative_pricing(app, client):
    with app.app_context():
        plan = ServicePlan.query.filter_by(slug="daily-home").first()
        size = SizeTier.query.filter_by(code="m-35").first()
        addon = AddonItem.query.filter_by(code="fridge-interior").first()
        area = ServiceArea.query.filter_by(city="桃園市", district="中壢區").first()
        expected = plan.base_price + size.extra_price + addon.price + area.travel_fee
        expected_hours = float(plan.base_hours + size.extra_hours + addon.extra_hours)

        resp = client.post(
            "/api/estimate",
            json={
                "plan_id": plan.id,
                "size_tier_id": size.id,
                "addon_ids": [addon.id],
                "area_id": area.id,
            },
        )
        assert resp.status_code == 200
        est = resp.get_json()["estimate"]
        assert est["estimated_price"] == expected
        assert est["estimated_hours"] == expected_hours


def test_estimate_api_rejects_unserved_area(app, client):
    with app.app_context():
        plan = ServicePlan.query.first()
        size = SizeTier.query.first()
        unserved = ServiceArea.query.filter_by(is_served=False).first()
        resp = client.post(
            "/api/estimate",
            json={"plan_id": plan.id, "size_tier_id": size.id, "area_id": unserved.id},
        )
        assert resp.status_code == 400
        assert "尚未開放" in resp.get_json()["error"]


def test_booking_create_lookup_and_masking(app, client):
    with app.app_context():
        plan = ServicePlan.query.filter_by(slug="deep-clean").first()
        size = SizeTier.query.filter_by(code="s-20").first()
        addon = AddonItem.query.filter_by(code="oven-clean").first()
        area = ServiceArea.query.filter_by(city="新北市", district="汐止區").first()
        expected_total = plan.base_price + size.extra_price + addon.price + area.travel_fee
        future_date = (date.today() + timedelta(days=3)).isoformat()

        resp = client.post(
            "/booking",
            data={
                "plan_id": str(plan.id),
                "size_tier_id": str(size.id),
                "addon_ids": [str(addon.id)],
                "area_id": str(area.id),
                "preferred_date": future_date,
                "time_slot": "afternoon",
                "address": "大同路二段 123 號 5 樓",
                "customer_name": "陳小華",
                "customer_phone": "0912-345-678",
                "customer_email": "hua@example.com",
                "notes": "家裡有兩隻貓",
                # Attempted client tampering should be completely ignored
                "estimated_price": "1",
            },
            follow_redirects=True,
        )
        assert resp.status_code == 200
        booking = Booking.query.first()
        assert booking is not None
        assert booking.estimated_price == expected_total
        assert booking.customer_phone == "0912345678"
        assert booking.customer_phone_last4 == "5678"
        assert booking.booking_code in resp.get_data(as_text=True)

        # Lookup with wrong last4 fails
        bad_lookup = client.post(
            "/lookup",
            data={"booking_code": booking.booking_code, "phone_last4": "0000"},
        )
        assert "找不到相符" in bad_lookup.get_data(as_text=True)

        # Lookup with valid code + last4 succeeds with masked personal info
        good_lookup = client.post(
            "/lookup",
            data={"booking_code": booking.booking_code, "phone_last4": "5678"},
        )
        html = good_lookup.get_data(as_text=True)
        assert booking.booking_code in html
        assert "0912345678" not in html
        assert "大同路二段 123 號 5 樓" not in html
        assert booking.masked_phone in html

        # Snapshot remains intact even if plan price changes later
        plan.base_price = 9999
        db.session.commit()
        refreshed = db.session.get(Booking, booking.id)
        assert refreshed.estimated_price == expected_total


def test_booking_validation_and_honeypot(app, client):
    with app.app_context():
        plan = ServicePlan.query.first()
        size = SizeTier.query.first()
        area = ServiceArea.query.filter_by(is_served=True).first()
        past_date = (date.today() - timedelta(days=1)).isoformat()

        # Invalid past date + bad phone returns 400
        bad = client.post(
            "/booking",
            data={
                "plan_id": str(plan.id),
                "size_tier_id": str(size.id),
                "area_id": str(area.id),
                "preferred_date": past_date,
                "time_slot": "morning",
                "address": "信義路五段 7 號",
                "customer_name": "林測試",
                "customer_phone": "12345",
            },
        )
        assert bad.status_code == 400
        assert Booking.query.count() == 0

        # Honeypot filled silently drops spam without saving
        spam = client.post(
            "/booking",
            data={
                "website": "http://spam.example",
                "plan_id": str(plan.id),
                "size_tier_id": str(size.id),
                "area_id": str(area.id),
                "preferred_date": (date.today() + timedelta(days=2)).isoformat(),
                "time_slot": "morning",
                "address": "信義路五段 7 號",
                "customer_name": "Spam Bot",
                "customer_phone": "0912345678",
            },
            follow_redirects=False,
        )
        assert spam.status_code == 302
        assert Booking.query.count() == 0


def test_admin_auth_and_status_update(app, client):
    # Unauthenticated access redirects to login
    assert client.get("/admin/").status_code == 302

    # Wrong password rejected
    bad_login = client.post("/admin/login", data={"password": "wrong"})
    assert bad_login.status_code == 401

    # Valid login works
    ok_login = client.post(
        "/admin/login",
        data={"password": TestConfig.ADMIN_PASSWORD},
        follow_redirects=True,
    )
    assert ok_login.status_code == 200
    assert "訂單管理後台" in ok_login.get_data(as_text=True)

    with app.app_context():
        plan = ServicePlan.query.first()
        size = SizeTier.query.first()
        area = ServiceArea.query.filter_by(is_served=True).first()
        client.post(
            "/booking",
            data={
                "plan_id": str(plan.id),
                "size_tier_id": str(size.id),
                "area_id": str(area.id),
                "preferred_date": (date.today() + timedelta(days=5)).isoformat(),
                "time_slot": "evening",
                "address": "南京東路三段 200 號",
                "customer_name": "張大明",
                "customer_phone": "0988777666",
            },
        )
        booking = Booking.query.first()
        update_resp = client.post(
            f"/admin/bookings/{booking.id}",
            data={"status": "confirmed", "admin_note": "已電聯確認排班"},
            follow_redirects=True,
        )
        assert update_resp.status_code == 200
        db.session.refresh(booking)
        assert booking.status == "confirmed"
        assert booking.admin_note == "已電聯確認排班"
