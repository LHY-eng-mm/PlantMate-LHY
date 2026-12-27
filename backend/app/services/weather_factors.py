"""天气周期系数（D1，纯函数模块）。

把「降雨/高温/低温/大风」转成可计算的周期系数，作为 D2 动态调度纯函数基础。
只依赖标准库 json/dataclasses/typing；不 import api/sqlalchemy/fastapi/httpx；不读 DB/网络/环境变量。
"""
from __future__ import annotations

import json
from typing import Any

HUMID_LOVING_FAMILIES = frozenset({"Nephrolepidaceae", "Pteridaceae", "Marantaceae"})
SUCCULENT_FAMILIES = frozenset({"Cactaceae", "Crassulaceae", "Asphodelaceae"})
DEFAULT_THRESHOLDS = {"rain_mm": 10.0, "heat_c": 35, "cold_c": 5, "wind_level": 6}


def _tags(species: Any) -> list[str]:
    """兼容 plant_tags 为 list 或 JSON 字符串；None/解析失败视为空。"""
    raw = getattr(species, "plant_tags", None) if species is not None else None
    if raw is None:
        return []
    if isinstance(raw, list):
        return [str(x) for x in raw]
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
            return [str(x) for x in parsed] if isinstance(parsed, list) else []
        except (ValueError, TypeError):
            return []
    return []


def is_humid_loving(species: Any) -> bool:
    if species is None:
        return False
    return getattr(species, "family_name", None) in HUMID_LOVING_FAMILIES or "humid_loving" in _tags(species)


def is_succulent(species: Any) -> bool:
    if species is None:
        return False
    return "succulent" in _tags(species) or getattr(species, "family_name", None) in SUCCULENT_FAMILIES


def compute_factors(today: Any, tomorrow: Any, species: Any = None, thresholds: dict | None = None) -> list[dict]:
    """按固定顺序 rain → heat → cold → wind 返回触发的因子列表。"""
    th = {**DEFAULT_THRESHOLDS, **(thresholds or {})}
    factors: list[dict] = []

    # rain
    if today.rain_mm >= th["rain_mm"] or tomorrow.rain_mm >= th["rain_mm"]:
        mm = max(today.rain_mm, tomorrow.rain_mm)
        day_label = "今天" if today.rain_mm >= tomorrow.rain_mm else "明天"
        days = 1 if mm < 25 else 2
        base = 1.2 + 0.15 * (days - 1)
        if is_succulent(species):
            base += 0.15
        elif is_humid_loving(species):
            base -= 0.10
        factors.append({
            "type": "rain", "care_types": ["watering"], "interval_factor": round(base, 2),
            "shift_hours": 0, "risk_level": "warning", "days": days,
            "reason": f"{day_label}预计降雨 {mm:.0f}mm，建议顺延 {days} 天浇水",
        })

    # heat
    if today.temp_max >= th["heat_c"] or tomorrow.temp_max >= th["heat_c"]:
        temp = max(today.temp_max, tomorrow.temp_max)
        if is_humid_loving(species):
            factor = 0.80
        elif is_succulent(species):
            factor = 0.95
        else:
            factor = 0.90
        factors.append({
            "type": "heat", "care_types": ["watering"], "interval_factor": factor,
            "shift_hours": -3, "risk_level": "warning", "days": 0,
            "reason": f"最高温 {temp}℃，浇水提前到清晨，注意遮阴",
        })

    # cold
    if today.temp_min <= th["cold_c"] or tomorrow.temp_min <= th["cold_c"]:
        temp = min(today.temp_min, tomorrow.temp_min)
        factors.append({
            "type": "cold", "care_types": ["watering"], "interval_factor": 1.25,
            "shift_hours": 0, "risk_level": "warning", "days": 0,
            "reason": f"最低温 {temp}℃，延长浇水间隔，注意防寒保温",
        })

    # wind
    if today.wind_level >= th["wind_level"] or tomorrow.wind_level >= th["wind_level"]:
        level = max(today.wind_level, tomorrow.wind_level)
        factors.append({
            "type": "wind", "care_types": ["setup"], "interval_factor": 1.00,
            "shift_hours": 0, "risk_level": "warning", "days": 0,
            "reason": f"风力 {level} 级，检查花盆固定",
        })

    return factors
