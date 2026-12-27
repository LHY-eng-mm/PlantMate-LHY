"""植物生长阶段模型（C1，纯函数，无 DB/网络依赖）。

按建档天数 + 月份 + 物种属性确定性判定阶段，返回阶段文案与养护系数，供 C2 驱动任务策略。
只依赖传入对象属性，不 import api/models，避免循环依赖。
"""
from __future__ import annotations

from datetime import datetime

SETTLING_DAYS = 14
COLD_MONTHS = {12, 1, 2}
DORMANT_TEMP_MIN = 12
FLOWERING_MONTHS = {3, 4, 5, 6, 9, 10, 11}

# stage → (label, tip, water_factor, fertilize_factor, prune_factor, repot_factor)
_STAGE_DEFS: dict[str, tuple] = {
    "settling": ("缓苗期", "缓苗期：减少浇水、避免施肥，保持通风与散射光", 0.8, 0.0, 0.0, 0.0),
    "growing": ("生长期", "生长期：保持正常浇水与施肥，充足散射光", 1.0, 1.0, 1.0, 1.0),
    "dormant": ("休眠期", "休眠期：控水停肥，注意避寒保温", 0.8, 0.0, 0.0, 0.0),
    "flowering": ("花期", "花期：稳定水分与光照，避免频繁搬动", 1.2, 1.0, 0.0, 0.0),
}


def compute_stage(plant, species, now: datetime | None = None) -> dict:
    """确定性计算生长阶段。返回 {stage,label,tip,water_factor,fertilize_factor,prune_factor,repot_factor}。

    plant: 需含 created_at（datetime）；species: 需含 temperature_min、plant_tags（可 None）。
    species 为 None（自定义植物）时不判 dormant/flowering，仅按 settling/growing。
    """
    now = now or datetime.now()
    created_at = getattr(plant, "created_at", None)
    base_day = created_at if created_at is not None else now
    age_days = (now.date() - base_day.date()).days

    if age_days <= SETTLING_DAYS:
        stage = "settling"
    else:
        tags = getattr(species, "plant_tags", None) or []
        temp_min = getattr(species, "temperature_min", None)
        temp_min = 10 if temp_min is None else temp_min
        if species is not None and now.month in COLD_MONTHS and temp_min >= DORMANT_TEMP_MIN:
            stage = "dormant"
        elif species is not None and "flowering" in tags and now.month in FLOWERING_MONTHS:
            stage = "flowering"
        else:
            stage = "growing"

    label, tip, water_factor, fertilize_factor, prune_factor, repot_factor = _STAGE_DEFS[stage]
    return {
        "stage": stage,
        "label": label,
        "tip": tip,
        "water_factor": water_factor,
        "fertilize_factor": fertilize_factor,
        "prune_factor": prune_factor,
        "repot_factor": repot_factor,
    }
