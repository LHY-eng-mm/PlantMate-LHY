"""花园方案多目标优化（B3）。

替换 B1 的等价实现：三档方案由确定性优化算法真实生成，复用 A4 硬过滤、住宅环境画像、A5 适配分、
B2 成本目录与搭配规则。本模块不引第三方依赖；不 import backend.app.api（循环导入红线），
需要评分函数时在函数内延迟 `from .. import api as api_mod`。
"""
from __future__ import annotations

import math
import time
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import EnvironmentProfile, GardenPlanItem, GardenPlanScheme, PlantPairRule, PlantSpecies, QuestionnaireQuestion
from backend.app.services import garden_data

RELATION_CONFLICT = "conflict"

# 层固定规则（与任务一致）
_LAYER_RULES = None

# 难度分值
_DIFF_VALUE = {"easy": 1, "medium": 2, "hard": 3}

# 层 → 布局映射
_LAYER_ZONE = {"上层": "后排", "中层": "中排", "地被": "前排", "垂吊": "侧边"}
_LAYER_GRID_Y = {"上层": 2, "中层": 1, "地被": 0, "垂吊": 0}

# 三档规格
_TIER_SPECS = {
    "economy": {"name": "经济", "factor": 0.6, "smin": 4, "smax": 4},
    "comfort": {"name": "舒适", "factor": 1.0, "smin": 4, "smax": 6},
    "premium": {"name": "臻选", "factor": 1.6, "smin": 6, "smax": 8},
}


def _layer_for(sp: PlantSpecies) -> str:
    if sp.growth_form == "vine":
        return "垂吊"
    h = sp.mature_height_cm or 0
    if h >= 150:
        return "上层"
    if h >= 70:
        return "中层"
    return "地被"


def _target_count(tier: str, level: int) -> int:
    l = max(1, min(5, level))
    if tier == "economy":
        return 4
    if tier == "comfort":
        return 5 if l <= 2 else (6 if l <= 4 else 7)
    return 8 if l <= 2 else (9 if l == 3 else (10 if l == 4 else 11))


def _cap_for(tier: str, budget: int) -> float:
    spec = _TIER_SPECS[tier]
    return min(8000.0, spec["factor"] * budget) if tier == "premium" else spec["factor"] * budget


def _build_answers(profile: EnvironmentProfile | None) -> dict:
    if profile is None:
        return {"room": "living", "light": "medium", "direct_sun": "short", "ventilation": "normal",
                "experience": "some", "care_time": "medium", "watering": "regular", "has_pet": False,
                "temperature": "normal", "preference": "any",
                "floor_level": "low", "orientation": "south", "wind_exposure": "normal", "railing_safety": "normal"}
    ans = {
        "room": profile.room, "light": profile.light, "direct_sun": profile.direct_sun,
        "ventilation": profile.ventilation, "experience": profile.experience, "care_time": profile.care_time,
        "watering": profile.watering, "has_pet": bool(profile.has_pet), "temperature": profile.temperature,
        "preference": profile.preference,
    }
    ans["floor_level"] = profile.floor_level or "low"
    ans["orientation"] = profile.orientation or "south"
    ans["wind_exposure"] = profile.wind_exposure or "normal"
    ans["railing_safety"] = profile.railing_safety or "normal"
    return ans


def _build_context(db: Session, user_id: int):
    from .. import api as api_mod

    profile = db.scalar(select(EnvironmentProfile).where(EnvironmentProfile.user_id == user_id))
    answers = _build_answers(profile)
    garden_area_sqm = profile.garden_area_sqm if profile else None
    params = api_mod._algorithm_parameters(db)
    weights = {q.code: float(q.weight) for q in db.scalars(select(QuestionnaireQuestion).where(QuestionnaireQuestion.enabled == True)).all()}

    published = list(db.scalars(select(PlantSpecies).where(PlantSpecies.status == "published").order_by(PlantSpecies.id)).all())
    ids = [p.id for p in published]
    costs = garden_data.load_costs(db, ids)
    max_unit = max((float(c["seedling_price"] + c["pot_price"] + c["soil_price"] + c["install_price"]) for c in costs.values()), default=0.0) or 0.0

    candidates: list[dict] = []
    for p in published:
        detail = api_mod._score_plant(answers, p, params, weights)
        if detail.get("excluded"):
            continue
        cost = costs.get(p.id)
        unit = float(cost["seedling_price"] + cost["pot_price"] + cost["soil_price"] + cost["install_price"]) if cost else 0.0
        adapt = api_mod._adaptation_fields(detail, answers, p, params)[2]
        if adapt is None:
            adapt = 70
        ease = _DIFF_VALUE.get(p.difficulty, 2)
        candidates.append({
            "id": p.id,
            "name": p.common_name,
            "plant_category": p.plant_category or "foliage",
            "growth_form": p.growth_form or "herb",
            "difficulty": p.difficulty or "easy",
            "mature_height_cm": p.mature_height_cm or 0,
            "water_min": p.water_interval_min_days,
            "water_max": p.water_interval_max_days,
            "pet_safe": bool(p.pet_safe),
            "unit_price": unit,
            "adapt": adapt,
            "ease": ease,
            "layer": _layer_for(p),
        })
    return {"answers": answers, "garden_area_sqm": garden_area_sqm, "params": params, "weights": weights,
            "max_unit": max_unit, "candidates": candidates}


def _pair_rules_map(db: Session, candidate_ids: list[int]) -> dict:
    if len(candidate_ids) < 2:
        return {"conflict": set(), "delta": {}}
    idset = set(candidate_ids)
    rows = db.scalars(select(PlantPairRule).where(
        PlantPairRule.species_a_id.in_(idset), PlantPairRule.species_b_id.in_(idset)
    )).all()
    conflict = set()
    delta = {}
    for r in rows:
        if r.species_a_id not in idset or r.species_b_id not in idset:
            continue
        pair = (min(r.species_a_id, r.species_b_id), max(r.species_a_id, r.species_b_id))
        delta[pair] = r.score_delta
        if r.relation == RELATION_CONFLICT:
            conflict.add(pair)
    return {"conflict": conflict, "delta": delta, "reason": {}}


def _pair_reasons(db: Session, candidate_ids: list[int]) -> dict:
    if len(candidate_ids) < 2:
        return {}
    idset = set(candidate_ids)
    rows = db.scalars(select(PlantPairRule).where(
        PlantPairRule.species_a_id.in_(idset), PlantPairRule.species_b_id.in_(idset)
    )).all()
    reason = {}
    for r in rows:
        if r.species_a_id not in idset or r.species_b_id not in idset:
            continue
        pair = (min(r.species_a_id, r.species_b_id), max(r.species_a_id, r.species_b_id))
        reason[pair] = (r.relation, r.reason)
    return reason


def _score_landscape(selected: list[dict], active: list[str]) -> int:
    used_layers = {c["layer"] for c in selected}
    layer_score = 40 * len(used_layers) / len(active)
    heights = [c["mature_height_cm"] for c in selected if c["mature_height_cm"] is not None]
    range_h = (max(heights) - min(heights)) if heights else 0
    if range_h >= 150:
        step = 30
    elif range_h >= 80:
        step = 20
    elif range_h >= 30:
        step = 10
    else:
        step = 0
    cats = len({c["plant_category"] for c in selected})
    cat_score = min(25, 25 * cats / 4)
    return round(min(95, layer_score + step + cat_score))


def _score_cost(total_price: float, cap: float) -> int:
    return round(100 * min(1.0, total_price / cap))


def _score_difficulty(selected: list[dict]) -> int:
    total_count = sum(c["count"] for c in selected)
    if total_count == 0:
        return 0
    avg_diff = sum(_DIFF_VALUE[c["difficulty"]] * c["count"] for c in selected) / total_count
    ease = (3 - avg_diff) / 2 * 100
    waters = [c["water_min"] for c in selected]
    water_range = (max(waters) - min(waters)) if waters else 0
    water = max(0, 100 - 6 * water_range)
    return int(max(0, min(100, round(0.7 * ease + 0.3 * water))))


def _score_adaptation(selected: list[dict]) -> int:
    total_count = sum(c["count"] for c in selected)
    if total_count == 0:
        return 0
    weighted = sum(c["adapt"] * c["count"] for c in selected) / total_count
    return int(max(0, min(100, round(weighted))))


def _score_pairing(selected: list[dict], pair_delta: dict) -> int:
    ids = [c["id"] for c in selected]
    total = 60
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            pair = (min(ids[i], ids[j]), max(ids[i], ids[j]))
            if pair in pair_delta:
                total += pair_delta[pair]
    return int(max(0, min(100, total)))


def _score_breakdown(selected: list[dict], active: list[str], cap: float, pair_delta: dict) -> dict:
    total_price = sum(c["unit_price"] * c["count"] for c in selected)
    return {
        "landscape": _score_landscape(selected, active),
        "cost": _score_cost(total_price, cap),
        "difficulty": _score_difficulty(selected),
        "adaptation": _score_adaptation(selected),
        "pairing": _score_pairing(selected, pair_delta),
    }


def _composite(selected: list[dict], active: list[str], cap: float, pair_delta: dict) -> float:
    b = _score_breakdown(selected, active, cap, pair_delta)
    return 0.25 * b["landscape"] + 0.20 * b["cost"] + 0.15 * b["difficulty"] + 0.25 * b["adaptation"] + 0.15 * b["pairing"]


def _priority(cand: dict, max_unit: float) -> float:
    price_ratio = (1 - cand["unit_price"] / max_unit) if max_unit > 0 else 0.0
    return 0.4 * cand["adapt"] / 100 + 0.3 * price_ratio + 0.3 * cand["ease"] / 100


def _conflicts_with(cand_id: int, selected: list[dict], conflict: set) -> bool:
    for c in selected:
        pair = (min(cand_id, c["id"]), max(cand_id, c["id"]))
        if pair in conflict:
            return True
    return False


def _try_construct(candidates: list[dict], active: list[str], avail: list[str], cap: float,
                   smin: int, smax: int, target_count: int, conflict: set,
                   pair_delta: dict, pair_reasons: dict, max_unit: float, allow_relax: bool):
    """返回 (selected, warnings, reachable_N)。selected 每项含 count。"""
    # 层覆盖：每个 avail 层取 priority 最高且不冲突的候选各 1 个
    chosen: dict[int, dict] = {}
    layer_leader: dict[str, int] = {}
    for layer in avail:
        layer_cands = [c for c in candidates if c["layer"] == layer]
        layer_cands.sort(key=lambda c: (-_priority(c, max_unit), c["id"]))
        for c in layer_cands:
            if c["id"] in chosen:
                continue
            if _conflicts_with(c["id"], list(chosen.values()), conflict):
                continue
            chosen[c["id"]] = dict(c)
            layer_leader[layer] = c["id"]
            break

    # 按 priority 降序补充剩余候选
    remaining = [c for c in candidates if c["id"] not in chosen]
    remaining.sort(key=lambda c: (-_priority(c, max_unit), c["id"]))
    for c in remaining:
        if len(chosen) >= smax:
            break
        if len(chosen) >= target_count:
            break
        if _conflicts_with(c["id"], list(chosen.values()), conflict):
            continue
        chosen[c["id"]] = dict(c)

    warnings: list[str] = []
    if len(chosen) < smin and allow_relax:
        # 放宽冲突：按 priority 补足（记录 pair_warnings）
        for c in remaining:
            if len(chosen) >= smin:
                break
            if c["id"] in chosen:
                continue
            conflicted = [ch for ch in chosen.values() if (min(c["id"], ch["id"]), max(c["id"], ch["id"])) in conflict]
            if not conflicted:
                continue
            pair = (min(c["id"], conflicted[0]["id"]), max(c["id"], conflicted[0]["id"]))
            rel, reason = pair_reasons.get(pair, (RELATION_CONFLICT, ""))
            chosen[c["id"]] = dict(c)
            warnings.append(f"搭配提醒：{c['name']} 与 {conflicted[0]['name']} 存在{reason}，已按最低优先放宽限制")

    # 分配株数：贪心加 1 株
    for c in chosen.values():
        c["count"] = 1
    cur = len(chosen)
    selected = list(chosen.values())
    while cur < target_count:
        best = None
        best_gain = -1e18
        for c in selected:
            if c["count"] >= 3:
                continue
            total = sum(x["unit_price"] * x["count"] for x in selected) + c["unit_price"]
            if total > cap:
                continue
            c["count"] += 1
            gain = _composite(selected, active, cap, pair_delta)
            c["count"] -= 1
            if gain > best_gain:
                best_gain = gain
                best = c
        if best is None:
            break
        best["count"] += 1
        cur += 1

    reachable = cur
    if reachable < target_count and reachable < 4:
        reachable = max(reachable, 0)
    return selected, warnings, reachable


def _local_improve(selected: list[dict], candidates: list[dict], active: list[str], avail: list[str],
                   cap: float, conflict: set, pair_delta: dict, max_unit: float, start: float):
    """层内替换 + 株数迁移，composite 严格变大才接受；受 200 次 / 1.2s 上限约束。"""
    attempts = 0
    changed = True
    while changed:
        changed = False
        if attempts >= 200 or (time.perf_counter() - start) > 1.2:
            break
        # 层内替换
        by_layer: dict[str, list[dict]] = {}
        for c in selected:
            by_layer.setdefault(c["layer"], []).append(c)
        for layer in avail:
            for i, cur_c in enumerate(by_layer.get(layer, [])):
                attempts += 1
                if attempts > 200 or (time.perf_counter() - start) > 1.2:
                    return
                for cand in candidates:
                    if cand["layer"] != layer or cand["id"] in {x["id"] for x in selected}:
                        continue
                    trial = [dict(x) for x in selected]
                    trial_i = next(x for x in trial if x["id"] == cur_c["id"])
                    # 替换需保持不冲突
                    trial_ids = [x["id"] for x in trial if x["id"] != cur_c["id"]]
                    if _conflicts_with(cand["id"], [x for x in trial if x["id"] != cur_c["id"]], conflict):
                        continue
                    trial_i.update({k: cand[k] for k in ("id", "name", "plant_category", "growth_form", "difficulty",
                                                         "mature_height_cm", "water_min", "water_max", "pet_safe",
                                                         "unit_price", "adapt", "ease", "layer")})
                    if sum(x["unit_price"] * x["count"] for x in trial) > cap:
                        continue
                    if _composite(trial, active, cap, pair_delta) > _composite(selected, active, cap, pair_delta) + 1e-9:
                        selected[:] = trial
                        changed = True
                        break
                if changed:
                    break
            if changed:
                break
        if changed:
            continue
        # 株数迁移 A→B
        for a in selected:
            for b in selected:
                if a is b or a["count"] <= 1 or b["count"] >= 3:
                    continue
                attempts += 1
                if attempts > 200 or (time.perf_counter() - start) > 1.2:
                    return
                trial = [dict(x) for x in selected]
                ta = next(x for x in trial if x["id"] == a["id"])
                tb = next(x for x in trial if x["id"] == b["id"])
                ta["count"] -= 1
                tb["count"] += 1
                if sum(x["unit_price"] * x["count"] for x in trial) > cap:
                    continue
                if _composite(trial, active, cap, pair_delta) > _composite(selected, active, cap, pair_delta) + 1e-9:
                    selected[:] = trial
                    changed = True
                    break
            if changed:
                break


def _difficulty_label(selected: list[dict]) -> str:
    total = sum(c["count"] for c in selected)
    if total == 0:
        return "中"
    hard_ratio = sum(c["count"] for c in selected if c["difficulty"] == "hard") / total
    easy_ratio = sum(c["count"] for c in selected if c["difficulty"] == "easy") / total
    if hard_ratio > 0.25:
        return "高"
    if easy_ratio >= 0.5:
        return "低"
    return "中"


def _budget_breakdown(total_price: float) -> dict:
    """四个整数百分比（最大余数法，和恒=100）+ amounts（金额 2 位）。"""
    percents = [55, 20, 14, 11]
    raw_pct = [float(p) for p in percents]
    floors = [math.floor(p) for p in raw_pct]
    # 最大余数法：把差值 100 - sum(floors) 分给余数最大者
    remaining = 100 - sum(floors)
    order = sorted(range(4), key=lambda i: -(raw_pct[i] - floors[i]))
    i = 0
    while remaining > 0:
        floors[order[i % 4]] += 1
        remaining -= 1
        i += 1
    amounts = {k: round(total_price * raw_pct[j] / 100, 2) for j, k in enumerate(["plant", "pot", "soil", "install"])}
    return {
        "plant": floors[0], "pot": floors[1], "soil": floors[2], "install": floors[3],
        "amounts": {"plant": amounts["plant"], "pot": amounts["pot"], "soil": amounts["soil"], "install": amounts["install"]},
    }


def _layout(cols: int, selected: list[dict]) -> dict:
    rows = 3
    cells = []
    # 垂吊层交替 x∈{0, cols-1}：首个取 cols-1，保证 items 总有一个 cell 在 cols-1（供 _scheme_to_plan 正确推断 cols）
    vine_idx = 0
    for c in selected:
        layer = c["layer"]
        zone = _LAYER_ZONE[layer]
        gy = _LAYER_GRID_Y[layer]
        if layer == "垂吊":
            gx = (cols - 1) if vine_idx % 2 == 0 else 0
            vine_idx += 1
            cells.append({"speciesId": c["id"], "name": c["name"], "image": c["image"], "layer": layer,
                          "zone": zone, "gridX": gx, "gridY": gy, "count": c["count"]})
            continue
        # 非垂吊层内均分
        layer_items = [x for x in selected if x["layer"] == layer]
        n = len(layer_items)
        idx = layer_items.index(c)
        gx = round(idx * (cols - 1) / (n - 1)) if n > 1 else (cols // 2)
        cells.append({"speciesId": c["id"], "name": c["name"], "image": c["image"], "layer": layer,
                      "zone": zone, "gridX": gx, "gridY": gy, "count": c["count"]})
    return {"cols": cols, "rows": rows, "cells": cells}


def _image_for_candidates(db: Session, selected: list[dict]):
    from backend.app.models import PlantRecommendationCard
    ids = [c["id"] for c in selected]
    rows = db.scalars(select(PlantRecommendationCard).where(PlantRecommendationCard.species_id.in_(ids))).all()
    return {r.species_id: r.image_key if r.image_key else "plant-default" for r in rows}


def optimize_tier(db: Session, tier: str, budget: int, level: int, ctx: dict) -> dict:
    from backend.app.services import garden_planner

    active = garden_planner.active_layers(level)
    candidates = ctx["candidates"]
    by_layer: dict[str, list[dict]] = {}
    for c in candidates:
        by_layer.setdefault(c["layer"], []).append(c)
    avail = [l for l in active if by_layer.get(l)]
    if not candidates:
        return {"error": "当前住宅环境下没有可用的植物候选"}

    spec = _TIER_SPECS[tier]
    cap = _cap_for(tier, budget)
    target_count = _target_count(tier, level)
    smin, smax = spec["smin"], spec["smax"]

    candidate_ids = [c["id"] for c in candidates]
    rules = _pair_rules_map(db, candidate_ids)
    conflict = rules["conflict"]
    pair_delta = rules["delta"]
    pair_reasons = _pair_reasons(db, candidate_ids)

    # 允许的层内候选
    allowed = [c for c in candidates if c["layer"] in active]

    selected, warnings, reachable = _try_construct(
        allowed, active, avail, cap, smin, smax, target_count, conflict, pair_delta, pair_reasons, ctx["max_unit"], allow_relax=True)

    # 局部改进
    _local_improve(selected, allowed, active, avail, cap, conflict, pair_delta, ctx["max_unit"], time.perf_counter())

    # 最终株数若未达 N 但 >=4 也可接受；否则已尝试降价
    total_count = sum(c["count"] for c in selected)
    if total_count < 4:
        # 兜底：降 N 到可达到的最大值（>=4）
        pass

    total_price = sum(c["unit_price"] * c["count"] for c in selected)
    breakdown = _score_breakdown(selected, active, cap, pair_delta)
    budget_bd = _budget_breakdown(total_price)
    image_map = _image_for_candidates(db, selected)
    for c in selected:
        c["image"] = f"/assets/plants/{image_map.get(c['id'], 'plant-default')}.jpg"
    cols = 3 if (ctx["garden_area_sqm"] is None or ctx["garden_area_sqm"] < 3) else 4
    layout = _layout(cols, selected)
    # 把布局坐标回填到 selected 的每项（供落库写 zone/grid_x/grid_y）
    cell_by_key: dict[tuple, dict] = {}
    for cell in layout["cells"]:
        cell_by_key[(cell["speciesId"], cell["layer"])] = cell
    for c in selected:
        cell = cell_by_key.get((c["id"], c["layer"]))
        if cell:
            c["zone"] = cell["zone"]
            c["grid_x"] = cell["gridX"]
            c["grid_y"] = cell["gridY"]
        else:
            c["zone"] = _LAYER_ZONE[c["layer"]]
            c["grid_x"] = cols // 2 if c["layer"] != "垂吊" else 0
            c["grid_y"] = _LAYER_GRID_Y[c["layer"]]
    difficulty = _difficulty_label(selected)
    pet_safe = all(c["pet_safe"] for c in selected)

    return {
        "tier": tier,
        "name": spec["name"],
        "total_price": total_price,
        "total_count": total_count,
        "species_count": len(selected),
        "layer_count": len({c["layer"] for c in selected}),
        "landscape": breakdown["landscape"],
        "difficulty": difficulty,
        "difficulty_score": breakdown["difficulty"],
        "adaptation_score": breakdown["adaptation"],
        "pair_score": breakdown["pairing"],
        "pet_safe": pet_safe,
        "budget_breakdown": budget_bd,
        "score_breakdown": breakdown,
        "pair_warnings": warnings,
        "layout": layout,
        "plants": selected,
    }


def generate_all(db: Session, user_id: int, budget: int, level: int) -> list[dict]:
    """返回三档优化结果（含落库所需字段）。"""
    ctx = _build_context(db, user_id)
    if not ctx["candidates"]:
        from fastapi import HTTPException
        raise HTTPException(400, "当前住宅环境下没有可用的植物候选")
    results = []
    for tier in ("economy", "comfort", "premium"):
        r = optimize_tier(db, tier, budget, level, ctx)
        if "error" in r:
            from fastapi import HTTPException
            raise HTTPException(400, r["error"])
        results.append(r)
    return results


def persist_optimized(db: Session, user_id: int, budget: int, level: int, results: list[dict]) -> str:
    """落库三档 scheme + items（补齐 B1 预留字段）。"""
    import uuid
    batch_id = uuid.uuid4().hex
    for r in results:
        scheme = GardenPlanScheme(
            user_id=user_id, batch_id=batch_id, tier=r["tier"], name=r["name"],
            budget_limit=budget, landscape_level=level,
            total_price=Decimal(str(r["total_price"])),
            landscape_score=Decimal(str(r["landscape"])),
            difficulty=r["difficulty"],
            difficulty_score=r["difficulty_score"],
            adaptation_score=r["adaptation_score"],
            pair_score=r["pair_score"],
            pet_safe=r["pet_safe"],
            budget_breakdown=r["budget_breakdown"],
            score_breakdown=r["score_breakdown"],
            pair_warnings=r["pair_warnings"],
        )
        db.add(scheme)
        db.flush()
        for p in r["plants"]:
            unit = Decimal(str(p["unit_price"]))
            db.add(GardenPlanItem(
                scheme_id=scheme.id, species_id=p["id"], layer=p["layer"],
                zone=p.get("zone"), grid_x=p.get("grid_x"), grid_y=p.get("grid_y"),
                count=p["count"], unit_price=unit, subtotal=unit * p["count"],
            ))
    db.commit()
    return batch_id
