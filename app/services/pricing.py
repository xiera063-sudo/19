from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Sequence

from app.extensions import db
from app.models import AddonItem, ServiceArea, ServicePlan, SizeTier


class PricingError(ValueError):
    """Raised when pricing inputs reference missing or unserved options."""


@dataclass(frozen=True)
class EstimateResult:
    plan: ServicePlan
    size_tier: SizeTier
    addons: list[AddonItem]
    area: ServiceArea | None
    base_price: int
    size_extra_price: int
    addons_total: int
    travel_fee: int
    estimated_price: int
    estimated_hours: Decimal

    def addons_snapshot(self) -> list[dict]:
        return [
            {
                "id": item.id,
                "code": item.code,
                "name": item.name,
                "price": item.price,
                "extra_hours": float(item.extra_hours),
                "unit_label": item.unit_label,
            }
            for item in self.addons
        ]

    def to_dict(self) -> dict:
        return {
            "plan": self.plan.to_dict(),
            "size_tier": self.size_tier.to_dict(),
            "addons": self.addons_snapshot(),
            "area": self.area.to_dict() if self.area else None,
            "base_price": self.base_price,
            "size_extra_price": self.size_extra_price,
            "addons_total": self.addons_total,
            "travel_fee": self.travel_fee,
            "estimated_price": self.estimated_price,
            "estimated_hours": float(self.estimated_hours),
        }


def calculate_estimate(
    *,
    plan_id: int,
    size_tier_id: int,
    addon_ids: Sequence[int] | None = None,
    area_id: int | None = None,
) -> EstimateResult:
    """Compute authoritative server-side estimate from DB pricing records."""
    plan = db.session.get(ServicePlan, plan_id)
    if not plan or not plan.is_active:
        raise PricingError("找不到所選的服務方案。")

    size_tier = db.session.get(SizeTier, size_tier_id)
    if not size_tier:
        raise PricingError("找不到所選的坪數級距。")

    unique_addon_ids = list(dict.fromkeys(int(aid) for aid in (addon_ids or [])))
    addons: list[AddonItem] = []
    if unique_addon_ids:
        found = (
            AddonItem.query.filter(
                AddonItem.id.in_(unique_addon_ids),
                AddonItem.is_active.is_(True),
            )
            .order_by(AddonItem.sort_order.asc(), AddonItem.id.asc())
            .all()
        )
        if len(found) != len(unique_addon_ids):
            raise PricingError("部分加購項目無效或已下架，請重新選擇。")
        addons = found

    area: ServiceArea | None = None
    travel_fee = 0
    if area_id:
        area = db.session.get(ServiceArea, area_id)
        if not area:
            raise PricingError("找不到所選的服務地區。")
        if not area.is_served:
            raise PricingError(
                f"很抱歉，目前尚未開放「{area.city}{area.district}」地區服務。"
            )
        travel_fee = int(area.travel_fee)

    base_price = int(plan.base_price)
    size_extra_price = int(size_tier.extra_price)
    addons_total = sum(int(item.price) for item in addons)
    estimated_price = base_price + size_extra_price + addons_total + travel_fee

    estimated_hours = (
        Decimal(str(plan.base_hours))
        + Decimal(str(size_tier.extra_hours))
        + sum((Decimal(str(item.extra_hours)) for item in addons), Decimal("0"))
    ).quantize(Decimal("0.1"))

    return EstimateResult(
        plan=plan,
        size_tier=size_tier,
        addons=addons,
        area=area,
        base_price=base_price,
        size_extra_price=size_extra_price,
        addons_total=addons_total,
        travel_fee=travel_fee,
        estimated_price=estimated_price,
        estimated_hours=estimated_hours,
    )
