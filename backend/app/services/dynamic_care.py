"""气象 + 生长需求动态调度（D2）。

每 30 分钟扫描今天/明天的 pending 任务，用 D1 气象因子自动改期，写留痕表并追加中文原因。
模块顶层不 import api（weather_days 在函数内惰性导入）。
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta

from sqlalchemy import select

from backend.app.core.config import get_settings
from backend.app.core.database import SessionLocal
from backend.app.models import CareTask, NotificationSetting, PlantSpecies, TaskAdjustment, UserPlant
from backend.app.services import weather_factors

WINDOW_DAYS = 2
MAX_ADJUST_PER_RUN = 200
HEAT_MORNING_HOUR = 6
COLD_DELAY_DAYS = 1
WATER_LITERS_PER_SAVED_WATERING = 0.5

# 特殊天气 -> 当日检查任务（rain 不生成，由 D2 顺延负责）
CHECK_TASK_MAP = {
    "heat": ("check_shade", "高温：把植物移到散射光处，避开正午暴晒"),
    "cold": ("check_cold", "低温：把植物移入室内或加盖保温，远离冷风口"),
    "wind": ("check_fix", "大风：检查并加固高处花盆，必要时移入室内"),
}


def ensure_risk_tasks(db, plant, factors, now) -> int:
    """按 D1 因子为高温/低温/大风生成当日检查任务（不 commit，返回新建条数）。"""
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    tomorrow_start = today_start + timedelta(days=1)
    created = 0
    for factor in factors:
        if factor["type"] not in CHECK_TASK_MAP:
            continue
        care_type, note = CHECK_TASK_MAP[factor["type"]]
        exists = db.scalar(select(CareTask.id).where(
            CareTask.user_plant_id == plant.id,
            CareTask.care_type == care_type,
            CareTask.scheduled_at >= today_start,
            CareTask.scheduled_at < tomorrow_start,
        ).limit(1))
        if exists:
            continue
        if now < today_start.replace(hour=9, minute=0):
            scheduled_at = today_start.replace(hour=9, minute=0)
        else:
            scheduled_at = now.replace(second=0, microsecond=0)
        db.add(CareTask(
            user_plant_id=plant.id, care_type=care_type, scheduled_at=scheduled_at,
            status="pending", note=note, planned_stage=plant.growth_stage,
            source="weather_risk", reminder_sent_at=now,
        ))
        created += 1
    return created


def _tag_for(factor: dict) -> str:
    if factor["type"] == "rain":
        return f"因降雨自动顺延 {factor['days']} 天"
    if factor["type"] == "heat":
        return "因高温自动提前至清晨"
    if factor["type"] == "cold":
        return "因低温自动顺延 1 天"
    return ""


def _append_tag(note: str | None, tag: str) -> str:
    current = (note or "").strip()
    if not current:
        return tag
    segments = current.split("；")
    if tag in segments:
        return current
    merged = current + "；" + tag
    if len(merged) <= 255:
        return merged
    # 截断原 note 使 tag 完整保留
    keep = 255 - len(tag) - 1
    return current[:keep] + "；" + tag


def _remove_tag(note: str | None, tag: str) -> str | None:
    current = (note or "").strip()
    if not current:
        return None
    segments = [s for s in current.split("；") if s and s != tag]
    if not segments:
        return None
    return "；".join(segments)


def run_dynamic_care_adjust() -> dict:
    """扫描并对今天/明天的 pending 任务按气象因子改期，返回 {"adjusted": int, "errors": int}。"""
    now = datetime.now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    window_end = today_start + timedelta(days=WINDOW_DAYS)
    settings = get_settings()
    thresholds = {
        "rain_mm": settings.weather_rain_mm, "heat_c": settings.weather_heat_c,
        "cold_c": settings.weather_cold_c, "wind_level": settings.weather_wind_level,
    }

    from backend.app import api as api_module

    adjusted = 0
    errors = 0
    db = SessionLocal()
    try:
        plants = list(db.scalars(select(UserPlant).where(UserPlant.archived == False).order_by(UserPlant.id)).all())
        species_map: dict[int, PlantSpecies | None] = {}
        for plant in plants:
            if plant.species_id:
                species_map[plant.id] = db.get(PlantSpecies, plant.species_id)
            else:
                species_map[plant.id] = None

        # 收集涉及的 user_id，一次查询 NotificationSetting 建立 user_id -> city 映射
        user_ids = {plant.user_id for plant in plants}
        settings_by_user: dict[int, str] = {}
        if user_ids:
            rows = db.scalars(select(NotificationSetting).where(NotificationSetting.user_id.in_(user_ids))).all()
            settings_by_user = {s.user_id: (s.city or "").strip() for s in rows if s.city}

        def _city_for(uid: int) -> str:
            city = settings_by_user.get(uid, "")
            return city or settings.weather_city or "南宁"

        # 按城市分组取天气：同轮同城只调一次 _weather_days
        city_weather: dict[str, tuple] = {}

        def _weather_for(city: str) -> tuple:
            if city not in city_weather:
                city_weather[city] = api_module._weather_days(city, settings.weather_key)
            return city_weather[city]

        for plant in plants:
            try:
                tasks = list(db.scalars(select(CareTask).where(
                    CareTask.user_plant_id == plant.id,
                    CareTask.status == "pending",
                    CareTask.scheduled_at >= today_start,
                    CareTask.scheduled_at < window_end,
                ).order_by(CareTask.scheduled_at, CareTask.id)).all())
                if not tasks:
                    continue
                species = species_map.get(plant.id)
                city = _city_for(plant.user_id)
                w_today, w_tomorrow, _ = _weather_for(city)
                factors = weather_factors.compute_factors(w_today, w_tomorrow, species=species, thresholds=thresholds)
                for factor in factors:
                    if factor["type"] == "wind":
                        continue
                    tag = _tag_for(factor)
                    for task in tasks:
                        if adjusted >= MAX_ADJUST_PER_RUN:
                            return {"adjusted": adjusted, "errors": errors}
                        if task.care_type not in factor["care_types"] or task.status != "pending":
                            continue
                        d = task.scheduled_at.date()
                        is_today = d == today_start.date()
                        is_tomorrow = d == (today_start + timedelta(days=1)).date()
                        if factor["type"] == "rain":
                            rain_today = w_today.rain_mm >= thresholds["rain_mm"]
                            rain_tomorrow = w_tomorrow.rain_mm >= thresholds["rain_mm"]
                            if not ((is_today and rain_today) or (is_tomorrow and rain_tomorrow)):
                                continue
                            new_at = task.scheduled_at + timedelta(days=factor["days"])
                        elif factor["type"] == "heat":
                            hot_today = w_today.temp_max >= thresholds["heat_c"]
                            hot_tomorrow = w_tomorrow.temp_max >= thresholds["heat_c"]
                            if not ((is_today and hot_today) or (is_tomorrow and hot_tomorrow)):
                                continue
                            morning = datetime.combine(d, time(HEAT_MORNING_HOUR, 0))
                            new_at = max(morning, task.scheduled_at + timedelta(hours=factor["shift_hours"]))
                            if new_at >= task.scheduled_at:
                                continue
                        elif factor["type"] == "cold":
                            cold_today = w_today.temp_min <= thresholds["cold_c"]
                            cold_tomorrow = w_tomorrow.temp_min <= thresholds["cold_c"]
                            if not ((is_today and cold_today) or (is_tomorrow and cold_tomorrow)):
                                continue
                            new_at = task.scheduled_at + timedelta(days=COLD_DELAY_DAYS)
                        else:
                            continue
                        if new_at == task.scheduled_at:
                            continue
                        # 幂等：已存在 (task_id, factor_type, today) 的 adjustment（含已撤回）跳过
                        exists = db.scalar(select(TaskAdjustment.id).where(
                            TaskAdjustment.task_id == task.id,
                            TaskAdjustment.factor_type == factor["type"],
                            TaskAdjustment.adjust_date == today_start.date(),
                        ))
                        if exists:
                            continue
                        before_at = task.scheduled_at
                        task.scheduled_at = new_at
                        task.note = _append_tag(task.note, tag)
                        db.add(TaskAdjustment(
                            task_id=task.id, user_plant_id=plant.id, factor_type=factor["type"],
                            reason=tag, before_at=before_at, after_at=new_at,
                            adjust_date=today_start.date(), created_at=now,
                        ))
                        adjusted += 1
                db.commit()
            except Exception:
                db.rollback()
                errors += 1
    finally:
        db.close()
    return {"adjusted": adjusted, "errors": errors}


def compute_care_savings(db, user_id: int, now: datetime | None = None) -> dict:
    """近 30 天 rain 因子自动顺延且最终未执行的浇水任务节水统计（只读，不写库）。"""
    now = now or datetime.now()
    since = now - timedelta(days=30)
    rows = db.execute(
        select(TaskAdjustment, CareTask)
        .join(CareTask, TaskAdjustment.task_id == CareTask.id)
        .join(UserPlant, TaskAdjustment.user_plant_id == UserPlant.id)
        .where(
            UserPlant.user_id == user_id,
            TaskAdjustment.factor_type == "rain",
            TaskAdjustment.created_at >= since,
        )
    ).all()
    adjusted_task_count = len(rows)
    reverted_count = 0
    saved_watering_count = 0
    for adj, task in rows:
        if adj.reverted_at is not None:
            reverted_count += 1
            continue
        if task.care_type != "watering":
            continue
        if task.status in ("skipped", "cancelled"):
            saved_watering_count += 1
        elif task.status in ("pending", "postponed") and task.scheduled_at < now:
            saved_watering_count += 1
    estimated_water_liters = round(saved_watering_count * WATER_LITERS_PER_SAVED_WATERING, 1)
    return {
        "saved_watering_count": saved_watering_count,
        "estimated_water_liters": estimated_water_liters,
        "adjusted_task_count": adjusted_task_count,
        "reverted_count": reverted_count,
    }
