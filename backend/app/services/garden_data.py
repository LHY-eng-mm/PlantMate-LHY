"""花园数据：真实建设成本 + 植物搭配关系（B3 唯一数据入口）。

提供默认成本估算规则、批量读取成本目录、批量读取搭配规则。api.py 只调用本模块，不写业务逻辑。
"""
from __future__ import annotations

import math
from decimal import Decimal

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from backend.app.models import PlantCostCatalog, PlantPairRule, PlantSpecies

RELATIONS = ("complementary", "compatible", "conflict")
DEFAULT_SCORE_DELTA = {"complementary": 12, "compatible": 5, "conflict": -30}

_GROWTH_BASE = {"tree": 55, "palm": 45, "shrub": 30, "vine": 18, "herb": 15, "succulent": 10}
_DIFFICULTY_FACTOR = {"easy": 1.0, "medium": 1.15, "hard": 1.35}
_ROOT_BASE = {"shallow": 8, "medium": 14, "deep": 22}


def normalize_pair(a: int, b: int) -> tuple[int, int]:
    """无序对归一：返回 (小 id, 大 id)。"""
    return (a, b) if a < b else (b, a)


def _pot_price(weight: int) -> int:
    if weight <= 3:
        return 15
    if weight <= 8:
        return 25
    if weight <= 15:
        return 45
    if weight <= 25:
        return 70
    if weight <= 35:
        return 100
    return 140


def _soil_weight_add(weight: int) -> int:
    if weight <= 5:
        return 0
    if weight <= 15:
        return 6
    if weight <= 30:
        return 14
    return 24


def default_cost_for(species: PlantSpecies) -> dict:
    """按固定属性规则估算 4 项单价（金额 Decimal；seedling 取 5 元倍数）。"""
    growth = species.growth_form or "herb"
    base = _GROWTH_BASE.get(growth, 15)
    height = species.mature_height_cm or 0
    if height <= 60:
        hf = 0.8
    elif height <= 150:
        hf = 1.0
    elif height <= 250:
        hf = 1.3
    else:
        hf = 1.6
    df = _DIFFICULTY_FACTOR.get(species.difficulty or "easy", 1.0)
    seedling_raw = base * hf * df
    seedling = math.floor(seedling_raw / 5 + 0.5) * 5

    weight = species.container_weight_kg or 0
    pot = _pot_price(weight)
    soil = _ROOT_BASE.get(species.root_type or "medium", 14) + _soil_weight_add(weight)
    install = min(300, 10 + weight + math.floor(height / 50) * 5)

    return {
        "seedling_price": Decimal(str(seedling)),
        "pot_price": Decimal(str(pot)),
        "soil_price": Decimal(str(soil)),
        "install_price": Decimal(str(install)),
        "currency": "CNY",
    }


def load_costs(db: Session, species_ids: list[int]) -> dict[int, dict]:
    """批量读 plant_cost_catalog；无记录的物种用 default_cost_for 现算兜底（不写库）。"""
    if not species_ids:
        return {}
    rows = db.scalars(select(PlantCostCatalog).where(PlantCostCatalog.species_id.in_(species_ids))).all()
    db_map = {r.species_id: r for r in rows}
    species = {s.id: s for s in db.scalars(select(PlantSpecies).where(PlantSpecies.id.in_(species_ids))).all()}
    result: dict[int, dict] = {}
    for sid in species_ids:
        if sid not in species:
            continue
        row = db_map.get(sid)
        if row:
            result[sid] = {
                "seedling_price": row.seedling_price,
                "pot_price": row.pot_price,
                "soil_price": row.soil_price,
                "install_price": row.install_price,
                "currency": row.currency,
            }
        else:
            result[sid] = default_cost_for(species[sid])
    return result


def load_pair_rules(db: Session, species_ids: list[int]) -> list[dict]:
    """返回两端都在 species_ids 内的规则；空或仅 1 个 id 返回 []；不抛异常。"""
    if len(species_ids) < 2:
        return []
    idset = set(species_ids)
    rows = db.scalars(select(PlantPairRule).where(
        or_(PlantPairRule.species_a_id.in_(idset), PlantPairRule.species_b_id.in_(idset))
    ).order_by(PlantPairRule.id)).all()
    return [
        {"id": r.id, "species_a_id": r.species_a_id, "species_b_id": r.species_b_id,
         "relation": r.relation, "reason": r.reason, "score_delta": r.score_delta}
        for r in rows if r.species_a_id in idset and r.species_b_id in idset
    ]
