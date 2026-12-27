"""养护任务规划器（C2）。

把「养护方案」统一转为具体日常任务，按 C1 生长阶段动态生成 setup/watering/fertilizing/pruning/repotting 五类任务。
只允许 import datetime、sqlalchemy、models.CareTask、.growth_stage；禁止 import api，避免循环导入。
所有查询走传入 db；本模块只 add、绝不 commit。
"""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import CareTask
from backend.app.services import growth_stage

STANDARD_WINDOW_DAYS = 28
GENERIC_WATER_BASE_DAYS = 10
FERTILIZE_BASE_DAYS = 21
PRUNE_BASE_DAYS = 28
SOURCE = "stage_planner"
CYCLIC_TYPES = ("watering", "fertilizing", "pruning", "repotting")


def setup_instruction(plant, species) -> str:
    """首次摆放任务文案（与 api._setup_instruction 逐字一致）。"""
    level = (species.light_level or "").lower()
    location = plant.location_name or "摆放位置"
    if "sun" in level or "direct" in level:
        guide = "放到每天能获得充足直射阳光的位置，盛夏正午注意遮阴"
    elif "bright" in level:
        guide = "放在靠窗的明亮散射光处，避免盛夏正午长时间暴晒"
    elif "low" in level:
        guide = "放在明亮通风处，避免强烈直射阳光；光线过暗时移近窗边"
    else:
        guide = "放在有柔和散射光、空气流通的位置，避免强烈直射阳光"
    return f"{species.common_name}：请放在{location}，{guide}"


def _interval(base_days: int, factor: float) -> int:
    """factor 为 C1 频率系数（0.8 拉长、1.2 缩短）；仅在 factor>0 时调用。"""
    return max(1, int(base_days / factor + 0.5))


def _factor_map(stage_result: dict) -> dict:
    return {
        "watering": stage_result["water_factor"],
        "fertilizing": stage_result["fertilize_factor"],
        "pruning": stage_result["prune_factor"],
        "repotting": stage_result["repot_factor"],
    }


def plan_for(db: Session, plant, species=None, plan=None, now=None, include_setup=True) -> dict:
    """按阶段规划任务；只 add 不 commit。返回创建统计。"""
    now = now or datetime.now()
    now = now.replace(hour=9, minute=0, second=0, microsecond=0)
    stage_result = growth_stage.compute_stage(plant, species, now)
    stage = stage_result["stage"]
    stage_label = stage_result["label"]
    factors = _factor_map(stage_result)

    created_by_type = {"watering": 0, "fertilizing": 0, "pruning": 0, "repotting": 0}
    setup_created = False

    def _existing_dates(care_type: str) -> set:
        return {t.scheduled_at.date() for t in db.scalars(select(CareTask).where(
            CareTask.user_plant_id == plant.id, CareTask.care_type == care_type, CareTask.status != "cancelled")).all()}

    def _add(care_type: str, scheduled_at: datetime, note: str | None, factor: float | None) -> None:
        db.add(CareTask(
            user_plant_id=plant.id, care_type=care_type, scheduled_at=scheduled_at, status="pending",
            note=note, planned_stage=stage, cycle_factor=factor, source=SOURCE,
        ))

    # setup
    if include_setup:
        has_setup = db.scalar(select(CareTask.id).where(
            CareTask.user_plant_id == plant.id, CareTask.care_type == "setup", CareTask.status != "cancelled"))
        if not has_setup:
            note = setup_instruction(plant, species) if species else f"将{plant.nickname}放在{plant.location_name}通风处，先避开暴晒并观察叶片状态"
            _add("setup", now, note, None)
            setup_created = True

    has_plan = plan is not None and any((plan.watering_days, plan.fertilizing_days, plan.pruning_days, plan.repotting_days))

    if has_plan:
        # 个性化：按 plan 字段 + 阶段系数
        for care_type in CYCLIC_TYPES:
            base = getattr(plan, f"{care_type}_days")
            if not base:
                continue
            factor = factors[care_type]
            if factor <= 0:
                continue
            eff = _interval(base, factor)
            horizon = min(base * 4, 365)
            dates = _existing_dates(care_type)
            offset = eff
            while offset <= horizon:
                scheduled_at = now + timedelta(days=offset)
                if scheduled_at.date() not in dates:
                    _add(care_type, scheduled_at, f"个性化计划：每 {eff} 天进行一次", factor)
                    created_by_type[care_type] += 1
                    dates.add(scheduled_at.date())
                offset += eff
    elif species is not None:
        # 标准：品种周期 + 阶段系数
        water_base = max(3, (species.water_interval_min_days + species.water_interval_max_days) // 2)
        water_eff = _interval(water_base, factors["watering"])
        dates = _existing_dates("watering")
        offset = water_eff
        while offset <= STANDARD_WINDOW_DAYS:
            scheduled_at = now + timedelta(days=offset)
            if scheduled_at.date() not in dates:
                _add("watering", scheduled_at, None, factors["watering"])
                created_by_type["watering"] += 1
                dates.add(scheduled_at.date())
            offset += water_eff
        if factors["fertilizing"] > 0:
            fertilize_eff = _interval(FERTILIZE_BASE_DAYS, factors["fertilizing"])
            dates = _existing_dates("fertilizing")
            offset = fertilize_eff
            while offset <= STANDARD_WINDOW_DAYS:
                scheduled_at = now + timedelta(days=offset)
                if scheduled_at.date() not in dates:
                    _add("fertilizing", scheduled_at, f"{stage_label}：每 {fertilize_eff} 天施肥一次", factors["fertilizing"])
                    created_by_type["fertilizing"] += 1
                    dates.add(scheduled_at.date())
                offset += fertilize_eff
        if factors["pruning"] > 0:
            prune_eff = _interval(PRUNE_BASE_DAYS, factors["pruning"])
            dates = _existing_dates("pruning")
            offset = prune_eff
            while offset <= STANDARD_WINDOW_DAYS:
                scheduled_at = now + timedelta(days=offset)
                if scheduled_at.date() not in dates:
                    _add("pruning", scheduled_at, f"{stage_label}：每 {prune_eff} 天修剪一次", factors["pruning"])
                    created_by_type["pruning"] += 1
                    dates.add(scheduled_at.date())
                offset += prune_eff
    else:
        # 自定义植物：仅 watering
        water_eff = _interval(GENERIC_WATER_BASE_DAYS, factors["watering"])
        dates = _existing_dates("watering")
        offset = water_eff
        while offset <= STANDARD_WINDOW_DAYS:
            scheduled_at = now + timedelta(days=offset)
            if scheduled_at.date() not in dates:
                _add("watering", scheduled_at, "暂无标准浇水周期，建议按盆土干湿手动判断", factors["watering"])
                created_by_type["watering"] += 1
                dates.add(scheduled_at.date())
            offset += water_eff

    return {"stage": stage, "stage_label": stage_label, "created_by_type": created_by_type, "setup_created": setup_created}


def regenerate_plant_tasks(db: Session, plant, species=None, now=None) -> dict:
    """删除周期性待办任务后按标准规则重建（不 commit）；setup 与 completed/skipped 保留。"""
    from sqlalchemy import delete
    deleted = db.execute(delete(CareTask).where(
        CareTask.user_plant_id == plant.id,
        CareTask.status.in_(("pending", "postponed")),
        CareTask.care_type.in_(CYCLIC_TYPES),
    ))
    removed = deleted.rowcount
    db.flush()
    result = plan_for(db, plant, species, plan=None, now=now, include_setup=True)
    created_total = sum(result["created_by_type"].values()) + (1 if result["setup_created"] else 0)
    return {
        "stage": result["stage"],
        "stage_label": result["stage_label"],
        "removed": removed,
        "created_total": created_total,
        "setup_created": result["setup_created"],
        "by_type": result["created_by_type"],
    }
