from __future__ import annotations

from collections import OrderedDict

from flask import Blueprint, render_template, request

from app.models import AddonItem, FAQItem, ServiceArea, ServicePlan, SizeTier

main_bp = Blueprint("main", __name__)


def _group_areas(areas: list[ServiceArea]) -> OrderedDict[str, list[ServiceArea]]:
    grouped: OrderedDict[str, list[ServiceArea]] = OrderedDict()
    for area in areas:
        grouped.setdefault(area.city, []).append(area)
    return grouped


@main_bp.route("/")
def index():
    plans = (
        ServicePlan.query.filter_by(is_active=True)
        .order_by(ServicePlan.sort_order.asc(), ServicePlan.id.asc())
        .all()
    )
    size_tiers = SizeTier.query.order_by(SizeTier.sort_order.asc(), SizeTier.id.asc()).all()
    featured_faqs = (
        FAQItem.query.filter_by(is_active=True)
        .order_by(FAQItem.sort_order.asc(), FAQItem.id.asc())
        .limit(4)
        .all()
    )
    served_cities = [
        row[0]
        for row in ServiceArea.query.with_entities(ServiceArea.city)
        .filter_by(is_served=True)
        .distinct()
        .order_by(ServiceArea.city.asc())
        .all()
    ]
    return render_template(
        "index.html",
        plans=plans,
        size_tiers=size_tiers,
        featured_faqs=featured_faqs,
        served_cities=served_cities,
    )


@main_bp.route("/pricing")
def pricing():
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
    served_areas = (
        ServiceArea.query.filter_by(is_served=True)
        .order_by(ServiceArea.sort_order.asc(), ServiceArea.id.asc())
        .all()
    )
    grouped_areas = _group_areas(served_areas)

    selected_plan = request.args.get("plan", "")
    selected_size = request.args.get("size", "")

    return render_template(
        "pricing.html",
        plans=plans,
        size_tiers=size_tiers,
        addons=addons,
        grouped_areas=grouped_areas,
        selected_plan=selected_plan,
        selected_size=selected_size,
    )


@main_bp.route("/areas")
def areas():
    city_filter = request.args.get("city", "").strip()
    query_text = request.args.get("q", "").strip()

    all_cities = [
        row[0]
        for row in ServiceArea.query.with_entities(ServiceArea.city)
        .distinct()
        .order_by(ServiceArea.sort_order.asc())
        .all()
    ]
    # Keep deterministic city display order
    ordered_cities = list(dict.fromkeys(all_cities))

    q = ServiceArea.query
    if city_filter:
        q = q.filter(ServiceArea.city == city_filter)
    if query_text:
        like_term = f"%{query_text}%"
        q = q.filter(
            (ServiceArea.district.ilike(like_term))
            | (ServiceArea.city.ilike(like_term))
            | (ServiceArea.note.ilike(like_term))
        )

    area_rows = q.order_by(ServiceArea.sort_order.asc(), ServiceArea.id.asc()).all()
    grouped = _group_areas(area_rows)

    free_count = sum(1 for a in area_rows if a.is_served and a.travel_fee == 0)
    fee_count = sum(1 for a in area_rows if a.is_served and a.travel_fee > 0)
    unserved_count = sum(1 for a in area_rows if not a.is_served)

    return render_template(
        "areas.html",
        grouped_areas=grouped,
        cities=ordered_cities,
        city_filter=city_filter,
        query_text=query_text,
        free_count=free_count,
        fee_count=fee_count,
        unserved_count=unserved_count,
    )


@main_bp.route("/faq")
def faq():
    active_category = request.args.get("category", "").strip()
    faqs = (
        FAQItem.query.filter_by(is_active=True)
        .order_by(FAQItem.sort_order.asc(), FAQItem.id.asc())
        .all()
    )
    categories = list(dict.fromkeys(item.category for item in faqs))
    if active_category and active_category in categories:
        filtered = [item for item in faqs if item.category == active_category]
    else:
        active_category = ""
        filtered = faqs

    grouped: OrderedDict[str, list[FAQItem]] = OrderedDict()
    for item in filtered:
        grouped.setdefault(item.category, []).append(item)

    return render_template(
        "faq.html",
        grouped_faqs=grouped,
        categories=categories,
        active_category=active_category,
    )
