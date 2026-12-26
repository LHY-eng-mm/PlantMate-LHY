"""花园方案计算与组装（B1）。

1:1 复刻 miniprogram/utils/garden-plans.ts 的 computePlans，供 B2/B3 在「不改接口契约」前提下替换优化算法。
本模块不引入第三方依赖；只做纯函数 + 组装 + 落库辅助。展示字段（name/petSafe/imageKey）从库取。
"""
from __future__ import annotations

import math
import uuid
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import (EnvironmentProfile, GardenPlanItem, GardenPlanScheme, PlantRecommendationCard, PlantSpecies)
from backend.app.schemas import (GardenBudgetAmountOut, GardenBudgetOut, GardenPlanGenerateOut, GardenPlantItemOut,
                                 GardenPlanOut, GardenPlanSummaryOut)

# 基准物种 species_id（published 池，取自 plant_species.id，勿按中文名模糊查）
PLANT_IDS = {
    "moneyTree": 8,     # 发财树
    "monstera": 5,      # 龟背竹
    "areca": 10,        # 散尾葵
    "parlorPalm": 11,   # 袖珍椰子
    "snake": 3,         # 虎尾兰
    "aloe": 20,         # 芦荟
    "jade": 21,         # 玉树
    "christmas": 23,    # 蟹爪兰
    "pothos": 1,        # 绿萝
    "bostonFern": 12,   # 波士顿蕨
}

FALLBACK = {"中层": "上层", "垂吊": "地被"}

TIERS = [
    {"id": "economy", "name": "经济", "factor": 0.6, "landscape": 3.4, "difficulty": "低",
     "budget": {"plant": 55, "pot": 20, "soil": 14, "install": 11},
     "plants": [("moneyTree", "上层"), ("parlorPalm", "中层"), ("snake", "地被"), ("pothos", "垂吊")]},
    {"id": "comfort", "name": "舒适", "factor": 1.0, "landscape": 4.2, "difficulty": "中",
     "budget": {"plant": 60, "pot": 18, "soil": 12, "install": 10},
     "plants": [("areca", "上层"), ("parlorPalm", "中层"), ("snake", "地被"), ("bostonFern", "垂吊")]},
    {"id": "premium", "name": "臻选", "factor": 1.6, "landscape": 4.8, "difficulty": "中",
     "budget": {"plant": 62, "pot": 17, "soil": 11, "install": 10},
     "plants": [("areca", "上层"), ("monstera", "上层"), ("parlorPalm", "中层"), ("christmas", "中层"), ("aloe", "地被"), ("bostonFern", "垂吊")]},
]

REUSE_WINDOW_MINUTES = 30


def _js_round(x: float) -> int:
    """JS Math.round 等价（向 +∞ 四舍五入），不能用 Python round（银行家舍入）。"""
    return math.floor(x + 0.5)


def active_layers(level: int) -> list[str]:
    if level <= 2:
        return ["上层", "地被"]
    if level <= 4:
        return ["上层", "中层", "地被"]
    return ["上层", "中层", "地被", "垂吊"]


def total_for(tier_id: str, level: int) -> int:
    l = max(1, min(5, level))
    if tier_id == "economy":
        return 4
    if tier_id == "comfort":
        return 7 if l >= 5 else (6 if l >= 3 else 5)
    return 11 if l >= 5 else (10 if l >= 4 else (9 if l >= 3 else 8))


def landscape_for(base: float, level: int) -> float:
    l = max(1, min(5, level))
    offset = (l - 3) * 0.15
    return min(5.0, math.floor((base + offset) * 10 + 0.5) / 10)


def price_for(tier: dict, budget: int) -> int:
    if tier["id"] == "premium":
        return min(8000, _js_round(budget * tier["factor"] / 50) * 50)
    return _js_round(budget * tier["factor"] / 50) * 50


def compute_plans(budget: int, level: int) -> list[dict]:
    """与前端 computePlans 逐字段等价；plants 含 species_id/layer/count。"""
    plans: list[dict] = []
    for tier in TIERS:
        layers = active_layers(level)
        layer_set = set(layers)
        assigned: list[dict] = []
        for key, layer in tier["plants"]:
            if layer not in layer_set:
                layer = FALLBACK.get(layer, "地被")
            assigned.append({"key": key, "species_id": PLANT_IDS[key], "layer": layer})
        species_count = len(assigned)
        total_count = total_for(tier["id"], level)
        base = total_count // species_count
        remainder = total_count - base * species_count
        plants: list[dict] = []
        for p in assigned:
            count = base + (1 if remainder > 0 else 0)
            if remainder > 0:
                remainder -= 1
            plants.append({**p, "count": count})
        layer_count = len({p["layer"] for p in plants})
        plans.append({
            "id": tier["id"],
            "tier": tier["id"],
            "name": tier["name"],
            "price": price_for(tier, budget),
            "layer_count": layer_count,
            "total_count": total_count,
            "species_count": species_count,
            "landscape": landscape_for(tier["landscape"], level),
            "difficulty": tier["difficulty"],
            "plants": plants,
            "budget": tier["budget"],
        })
    return plans


def _contents(db: Session, plant_ids: list[int]) -> dict[int, PlantRecommendationCard]:
    if not plant_ids:
        return {}
    rows = db.scalars(select(PlantRecommendationCard).where(PlantRecommendationCard.species_id.in_(plant_ids))).all()
    return {row.species_id: row for row in rows}


def _species_by_id(db: Session, plant_ids: list[int]) -> dict[int, PlantSpecies]:
    if not plant_ids:
        return {}
    rows = db.scalars(select(PlantSpecies).where(PlantSpecies.id.in_(plant_ids))).all()
    return {row.id: row for row in rows}


def _image_key(species_id: int, contents: dict) -> str:
    card = contents.get(species_id)
    return card.image_key if card and card.image_key else "plant-default"


def enrich_plans(db: Session, plans: list[dict]) -> list[dict]:
    """从库补齐 name/petSafe/imageKey/image，并计算每档 petSafe。"""
    ids: list[int] = []
    for plan in plans:
        for p in plan["plants"]:
            if p["species_id"] not in ids:
                ids.append(p["species_id"])
    species = _species_by_id(db, ids)
    contents = _contents(db, ids)
    enriched: list[dict] = []
    for plan in plans:
        plants_out: list[dict] = []
        for p in plan["plants"]:
            sp = species[p["species_id"]]
            ik = _image_key(p["species_id"], contents)
            plants_out.append({
                "species_id": p["species_id"],
                "name": sp.common_name,
                "image": f"/assets/plants/{ik}.jpg",
                "image_key": ik,
                "layer": p["layer"],
                "count": p["count"],
                "pet_safe": bool(sp.pet_safe),
            })
        plan["plants_out"] = plants_out
        plan["pet_safe"] = all(x["pet_safe"] for x in plants_out)
        enriched.append(plan)
    return enriched


def persist_batch(db: Session, user_id: int, budget: int, level: int, plans: list[dict]) -> str:
    """落库 3 档 scheme + items，返回 batch_id；要求 plans 已 enrich。"""
    batch_id = uuid.uuid4().hex
    for plan in plans:
        scheme = GardenPlanScheme(
            user_id=user_id,
            batch_id=batch_id,
            tier=plan["tier"],
            name=plan["name"],
            budget_limit=budget,
            landscape_level=level,
            total_price=Decimal(str(plan["price"])),
            landscape_score=Decimal(str(plan["landscape"])),
            difficulty=plan["difficulty"],
            pet_safe=plan["pet_safe"],
            budget_breakdown=plan["budget"],
        )
        db.add(scheme)
        db.flush()
        for p in plan["plants_out"]:
            db.add(GardenPlanItem(scheme_id=scheme.id, species_id=p["species_id"], layer=p["layer"], count=p["count"]))
    db.commit()
    return batch_id


def find_recent_batch(db: Session, user_id: int, budget: int, level: int) -> str | None:
    since = datetime.now() - timedelta(minutes=REUSE_WINDOW_MINUTES)
    batch_id = db.scalar(
        select(GardenPlanScheme.batch_id)
        .where(GardenPlanScheme.user_id == user_id, GardenPlanScheme.budget_limit == budget,
               GardenPlanScheme.landscape_level == level, GardenPlanScheme.created_at >= since)
        .order_by(GardenPlanScheme.created_at.desc(), GardenPlanScheme.id.desc())
        .limit(1)
    )
    if not batch_id:
        return None
    # 环境失效：用户改过住宅环境/宠物答案后，同预算+层级必须重新生成
    profile = db.scalar(select(EnvironmentProfile).where(EnvironmentProfile.user_id == user_id))
    if profile is not None:
        first_created = db.scalar(select(GardenPlanScheme.created_at).where(GardenPlanScheme.batch_id == batch_id).order_by(GardenPlanScheme.id).limit(1))
        if first_created is not None and profile.updated_at is not None and first_created < profile.updated_at:
            return None
    return batch_id


def _scheme_to_plan(db: Session, scheme: GardenPlanScheme) -> GardenPlanOut:
    items = list(db.scalars(select(GardenPlanItem).where(GardenPlanItem.scheme_id == scheme.id).order_by(GardenPlanItem.id)).all())
    species = _species_by_id(db, [it.species_id for it in items])
    contents = _contents(db, [it.species_id for it in items])
    plants = [GardenPlantItemOut(
        species_id=it.species_id,
        name=species[it.species_id].common_name,
        image=f"/assets/plants/{_image_key(it.species_id, contents)}.jpg",
        image_key=_image_key(it.species_id, contents),
        layer=it.layer or "",
        count=it.count,
        pet_safe=bool(species[it.species_id].pet_safe),
        zone=it.zone,
        grid_x=it.grid_x,
        grid_y=it.grid_y,
        unit_price=float(it.unit_price) if it.unit_price is not None else None,
        subtotal=float(it.subtotal) if it.subtotal is not None else None,
        pair_note=it.pair_note,
    ) for it in items]
    # 组装 layout（由 items 读取 + 环境画像定 cols，不落库）
    layout = None
    if any(it.grid_x is not None or it.grid_y is not None for it in items):
        profile = db.scalar(select(EnvironmentProfile).where(EnvironmentProfile.user_id == scheme.user_id))
        area = profile.garden_area_sqm if profile else None
        # 面积优先；旧方案若已存在 x=3 的单元格，则不能被后续缩小面积误判回 3 列导致越界
        max_x = max((it.grid_x for it in items if it.grid_x is not None), default=0)
        cols = 4 if ((area is not None and area >= 3) or max_x >= 3) else 3
        cells = [{"speciesId": it.species_id, "name": species[it.species_id].common_name,
                  "image": f"/assets/plants/{_image_key(it.species_id, contents)}.jpg", "layer": it.layer or "",
                  "zone": it.zone, "gridX": it.grid_x, "gridY": it.grid_y, "count": it.count} for it in items]
        layout = {"cols": cols, "rows": 3, "cells": cells}
    # budget_breakdown：4 个百分比喂 GardenBudgetOut，amounts 喂 budget_amounts
    breakdown = scheme.budget_breakdown or {}
    amounts = breakdown.get("amounts") if isinstance(breakdown, dict) else None
    budget_amounts = GardenBudgetAmountOut(**(amounts)) if amounts else None
    return GardenPlanOut(
        id=scheme.tier,
        scheme_id=scheme.id,
        tier=scheme.tier,
        name=scheme.name or "",
        price=int(scheme.total_price) if scheme.total_price is not None else 0,
        layer_count=len({p.layer for p in plants}),
        total_count=sum(p.count for p in plants),
        species_count=len(plants),
        landscape=float(scheme.landscape_score) if scheme.landscape_score is not None else 0.0,
        difficulty=scheme.difficulty or "",
        pet_safe=bool(scheme.pet_safe),
        plants=plants,
        budget=GardenBudgetOut(**{k: breakdown.get(k, 0) for k in ("plant", "pot", "soil", "install")}),
        budget_amounts=budget_amounts,
        score_breakdown=scheme.score_breakdown,
        pair_warnings=scheme.pair_warnings or [],
        layout=layout,
    )


def load_batch_plans(db: Session, batch_id: str) -> list[GardenPlanOut]:
    schemes = list(db.scalars(select(GardenPlanScheme).where(GardenPlanScheme.batch_id == batch_id).order_by(GardenPlanScheme.id)).all())
    return [_scheme_to_plan(db, s) for s in schemes]


def get_scheme(db: Session, user_id: int, scheme_id: int) -> GardenPlanOut | None:
    scheme = db.scalar(select(GardenPlanScheme).where(GardenPlanScheme.id == scheme_id, GardenPlanScheme.user_id == user_id))
    if not scheme:
        return None
    return _scheme_to_plan(db, scheme)


def list_summaries(db: Session, user_id: int, limit: int) -> list[GardenPlanSummaryOut]:
    rows = list(db.scalars(
        select(GardenPlanScheme).where(GardenPlanScheme.user_id == user_id)
        .order_by(GardenPlanScheme.created_at.desc(), GardenPlanScheme.id.desc()).limit(limit)
    ).all())
    return [GardenPlanSummaryOut(
        scheme_id=s.id,
        batch_id=s.batch_id,
        tier=s.tier,
        name=s.name or "",
        price=int(s.total_price) if s.total_price is not None else 0,
        budget_limit=s.budget_limit,
        level=s.landscape_level or 0,
        landscape=float(s.landscape_score) if s.landscape_score is not None else 0.0,
        difficulty=s.difficulty or "",
        pet_safe=bool(s.pet_safe),
        created_at=s.created_at,
    ) for s in rows]


def generate(db: Session, user_id: int, budget: int, level: int) -> GardenPlanGenerateOut:
    from backend.app.services import garden_optimizer

    batch_id = find_recent_batch(db, user_id, budget, level)
    reused = batch_id is not None
    if not batch_id:
        results = garden_optimizer.generate_all(db, user_id, budget, level)
        batch_id = garden_optimizer.persist_optimized(db, user_id, budget, level, results)
    plan_outs = load_batch_plans(db, batch_id)
    created = db.scalar(select(GardenPlanScheme.created_at).where(GardenPlanScheme.batch_id == batch_id).order_by(GardenPlanScheme.id).limit(1))
    return GardenPlanGenerateOut(
        batch_id=batch_id, budget=budget, level=level,
        generated_at=created or datetime.now(), reused=reused, plans=plan_outs,
    )
