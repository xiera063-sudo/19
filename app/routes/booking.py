from __future__ import annotations

import json
import re
from collections import OrderedDict
from datetime import date

from flask import Blueprint, abort, flash, jsonify, redirect, render_template, request, url_for

from app.extensions import csrf, db
from app.models import AddonItem, Booking, ServiceArea, ServicePlan, SizeTier, generate_booking_code
from app.services.notifications import notify_new_booking
from app.services.pricing import PricingError, calculate_estimate

booking_bp = Blueprint("booking", __name__)

PHONE_CLEAN_RE = re.compile(r"[\s\-()]+")
TW_MOBILE_RE = re.compile(r"^09\d{8}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _normalize_phone(raw: str) -> str:
    return PHONE_CLEAN_RE.sub("", (raw or "").strip())


def _group_served_areas() -> OrderedDict[str, list[ServiceArea]]:
    areas = (
        ServiceArea.query.filter_by(is_served=True)
        .order_by(ServiceArea.sort_order.asc(), ServiceArea.id.asc())
        .all()
    )
    grouped: OrderedDict[str, list[ServiceArea]] = OrderedDict()
    for area in areas:
        grouped.setdefault(area.city, []).append(area)
    return grouped


def _parse_int_list(values) -> list[int]:
    parsed: list[int] = []
    for raw in values or []:
        try:
            parsed.append(int(raw))
        except (TypeError, ValueError):
            continue
    return parsed


def _create_unique_booking_code() -> str:
    for _ in range(10):
        code = generate_booking_code()
        if not Booking.query.filter_by(booking_code=code).first():
            return code
    return generate_booking_code()


@booking_bp.route("/api/areas", methods=["GET"])
def api_areas():
    city = request.args.get("city", "").strip()
    include_unserved = request.args.get("all", "0") == "1"

    q = ServiceArea.query
    if city:
        q = q.filter(ServiceArea.city == city)
    if not include_unserved:
        q = q.filter(ServiceArea.is_served.is_(True))

    areas = q.order_by(ServiceArea.sort_order.asc(), ServiceArea.id.asc()).all()
    return jsonify({"areas": [a.to_dict() for a in areas]})


@booking_bp.route("/api/estimate", methods=["POST"])
@csrf.exempt
def api_estimate():
    payload = request.get_json(silent=True) or {}
    try:
        plan_id = int(payload.get("plan_id", 0))
        size_tier_id = int(payload.get("size_tier_id", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "方案或坪數格式不正確。"}), 400

    addon_ids = _parse_int_list(payload.get("addon_ids", []))
    raw_area_id = payload.get("area_id")
    area_id = None
    if raw_area_id not in (None, "", 0, "0"):
        try:
            area_id = int(raw_area_id)
        except (TypeError, ValueError):
            return jsonify({"error": "服務地區格式不正確。"}), 400

    try:
        estimate = calculate_estimate(
            plan_id=plan_id,
            size_tier_id=size_tier_id,
            addon_ids=addon_ids,
            area_id=area_id,
        )
    except PricingError as exc:
        return jsonify({"error": str(exc)}), 400

    return jsonify({"estimate": estimate.to_dict()})


@booking_bp.route("/booking", methods=["GET", "POST"])
def create_booking():
    plans = (
        ServicePlan.query.filter_by(is_active=True)
        .order_by(ServicePlan.sort_order.asc(), ServicePlan.id.asc())
        .all()
    )
    size_tiers = SizeTier.query.order_by(SizeTier.sort_order.asc(), SizeTier.id.asc()).all()
    addons = (
        AddonItem.query.filter_by(is_active=True)
        .order_by(AddonItem.sort_order.asc(), AddonItem.id.asc())
        .all()
    )
    grouped_areas = _group_served_areas()

    if request.method == "GET":
        # Support pre-fill from /pricing estimator query parameters
        selected_plan_id = request.args.get("plan_id", type=int)
        if not selected_plan_id:
            plan_slug = request.args.get("plan", "").strip()
            if plan_slug:
                matched = next((p for p in plans if p.slug == plan_slug), None)
                if matched:
                    selected_plan_id = matched.id
        if not selected_plan_id and plans:
            selected_plan_id = plans[0].id

        selected_size_id = request.args.get("size_tier_id", type=int)
        if not selected_size_id and size_tiers:
            selected_size_id = size_tiers[0].id

        selected_area_id = request.args.get("area_id", type=int)
        selected_addon_ids = _parse_int_list(request.args.getlist("addon_ids"))
        return render_template(
            "booking.html",
            plans=plans,
            size_tiers=size_tiers,
            addons=addons,
            grouped_areas=grouped_areas,
            time_slots=Booking.TIME_SLOT_LABELS,
            min_date=date.today().isoformat(),
            form_data={
                "plan_id": selected_plan_id,
                "size_tier_id": selected_size_id,
                "area_id": selected_area_id or "",
                "addon_ids": selected_addon_ids,
                "preferred_date": "",
                "time_slot": "morning",
                "address": "",
                "customer_name": "",
                "customer_phone": "",
                "customer_email": "",
                "notes": "",
            },
            errors={},
        )

    # Honeypot anti-bot trap (silent fake success if filled)
    if request.form.get("website", "").strip():
        flash("已收到您的預約資訊，我們將儘速確認。", "success")
        return redirect(url_for("main.index"))

    selected_plan_id = request.form.get("plan_id", type=int)
    selected_size_id = request.form.get("size_tier_id", type=int)
    selected_area_id = request.form.get("area_id", type=int)
    selected_addon_ids = _parse_int_list(request.form.getlist("addon_ids"))
    preferred_date_raw = request.form.get("preferred_date", "").strip()
    time_slot = request.form.get("time_slot", "").strip()
    address = request.form.get("address", "").strip()
    customer_name = request.form.get("customer_name", "").strip()
    customer_phone_raw = request.form.get("customer_phone", "").strip()
    customer_phone = _normalize_phone(customer_phone_raw)
    customer_email = request.form.get("customer_email", "").strip()
    notes = request.form.get("notes", "").strip()

    form_data = {
        "plan_id": selected_plan_id or "",
        "size_tier_id": selected_size_id or "",
        "area_id": selected_area_id or "",
        "addon_ids": selected_addon_ids,
        "preferred_date": preferred_date_raw,
        "time_slot": time_slot,
        "address": address,
        "customer_name": customer_name,
        "customer_phone": customer_phone_raw,
        "customer_email": customer_email,
        "notes": notes,
    }

    errors: dict[str, str] = {}
    estimate = None

    if not selected_plan_id:
        errors["plan_id"] = "請選擇服務方案。"
    if not selected_size_id:
        errors["size_tier_id"] = "請選擇空間坪數級距。"
    if not selected_area_id:
        errors["area_id"] = "請選擇服務地區。"

    if selected_plan_id and selected_size_id and selected_area_id:
        try:
            estimate = calculate_estimate(
                plan_id=selected_plan_id,
                size_tier_id=selected_size_id,
                addon_ids=selected_addon_ids,
                area_id=selected_area_id,
            )
        except PricingError as exc:
            errors["pricing"] = str(exc)

    preferred_date = None
    if not preferred_date_raw:
        errors["preferred_date"] = "請選擇希望服務日期。"
    else:
        try:
            preferred_date = date.fromisoformat(preferred_date_raw)
            if preferred_date < date.today():
                errors["preferred_date"] = "預約日期不可早於今天。"
        except ValueError:
            errors["preferred_date"] = "日期格式不正確。"

    if time_slot not in Booking.TIME_SLOT_LABELS:
        errors["time_slot"] = "請選擇希望時段。"

    if len(address) < 5:
        errors["address"] = "請填寫完整服務地址（路名／巷弄／門牌與樓層）。"
    elif len(address) > 220:
        errors["address"] = "地址長度過長，請精簡填寫。"

    if len(customer_name) < 2:
        errors["customer_name"] = "請填寫聯絡人姓名（至少 2 個字）。"
    elif len(customer_name) > 80:
        errors["customer_name"] = "姓名長度不可超過 80 字。"

    if not TW_MOBILE_RE.match(customer_phone):
        errors["customer_phone"] = "請輸入正確的台灣手機號碼（例：0912345678）。"

    if customer_email and not EMAIL_RE.match(customer_email):
        errors["customer_email"] = "Email 格式不正確。"

    if len(notes) > 800:
        errors["notes"] = "備註內容不可超過 800 字。"

    if errors or estimate is None or preferred_date is None:
        flash("請確認下方標示欄位後再送出預約。", "error")
        return (
            render_template(
                "booking.html",
                plans=plans,
                size_tiers=size_tiers,
                addons=addons,
                grouped_areas=grouped_areas,
                time_slots=Booking.TIME_SLOT_LABELS,
                min_date=date.today().isoformat(),
                form_data=form_data,
                errors=errors,
            ),
            400,
        )

    assert estimate.area is not None
    booking = Booking(
        booking_code=_create_unique_booking_code(),
        plan_id=estimate.plan.id,
        size_tier_id=estimate.size_tier.id,
        area_id=estimate.area.id,
        plan_name_snapshot=estimate.plan.name,
        size_label_snapshot=estimate.size_tier.label,
        base_price_snapshot=estimate.base_price,
        size_extra_price_snapshot=estimate.size_extra_price,
        addons_total_snapshot=estimate.addons_total,
        addons_snapshot_json=json.dumps(estimate.addons_snapshot(), ensure_ascii=False),
        preferred_date=preferred_date,
        time_slot=time_slot,
        city=estimate.area.city,
        district=estimate.area.district,
        address=address,
        travel_fee=estimate.travel_fee,
        estimated_price=estimate.estimated_price,
        estimated_hours=estimate.estimated_hours,
        customer_name=customer_name,
        customer_phone=customer_phone,
        customer_phone_last4=customer_phone[-4:],
        customer_email=customer_email or None,
        notes=notes or None,
        status=Booking.STATUS_PENDING,
    )
    db.session.add(booking)
    db.session.commit()

    notify_new_booking(booking)

    return redirect(url_for("booking.booking_success", booking_code=booking.booking_code))


@booking_bp.route("/booking/success/<booking_code>")
def booking_success(booking_code: str):
    booking = Booking.query.filter_by(booking_code=booking_code.upper()).first()
    if not booking:
        abort(404)
    return render_template("booking_success.html", booking=booking)


@booking_bp.route("/lookup", methods=["GET", "POST"])
def lookup():
    booking = None
    searched = False
    booking_code = ""
    phone_last4 = ""
    error_message = ""

    if request.method == "POST":
        searched = True
        booking_code = request.form.get("booking_code", "").strip().upper()
        phone_last4 = re.sub(r"\D+", "", request.form.get("phone_last4", "").strip())

        if not booking_code or len(phone_last4) != 4:
            error_message = "請輸入完整預約編號與手機末 4 碼。"
        else:
            booking = Booking.query.filter_by(
                booking_code=booking_code,
                customer_phone_last4=phone_last4,
            ).first()
            if not booking:
                error_message = "找不到相符的預約紀錄，請確認預約編號與手機末 4 碼是否正確。"

    elif request.args.get("code"):
        booking_code = request.args.get("code", "").strip().upper()

    return render_template(
        "lookup.html",
        booking=booking,
        searched=searched,
        booking_code=booking_code,
        phone_last4=phone_last4,
        error_message=error_message,
    )
