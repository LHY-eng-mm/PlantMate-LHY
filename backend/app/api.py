from datetime import date, datetime, timedelta
import json
import time as _time
import uuid
from pathlib import Path
import httpx
from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session
from .core.config import get_settings
from .core.database import SessionLocal, get_db
from .core.security import create_token, verify_password
from .dependencies import current_admin, current_user, current_user_optional
from .models import (AIConversation, AIConversationMessage, AdminUser, AuditLog, CareTask, DiagnosisJob, EnvironmentProfile, GardenPlanItem, GardenPlanScheme, NotificationSetting, PersonalizedCarePlan, PlantCostCatalog, PlantGrowthRecord, PlantPairRule, PlantRecommendationCard,
                     PlantSpecies, QuestionnaireOption, QuestionnaireQuestion, RecognitionJob, RecommendationAlgorithmConfig, RecommendationProfile, SavedRecommendation, TaskAdjustment, User, UserPlant)
from .schemas import (AdminLoginIn, AISourceOut, AskAIIn, AskAIOut, DevLoginIn, EnvironmentProfileOut, NotificationSettingIn,
                      NotificationSettingOut, PlantListOut, PlantOut, PlantReminderIn, QuestionnaireIn, RecommendationCard,
                      RecommendationStatusOut, SubscribeAckIn, TaskGroupOut, TaskItem, TaskOut, TaskPostponeIn,
                      TaskSkipIn, TokenOut, UserOut, UserPlantCreate, UserPlantOut, UserPlantUpdateIn, UserUpdateIn, WechatLoginIn,
                      TaskCatchUpIn, CatchUpOut,
                      GrowthRecordOut, GrowthRecordIn, GrowthRecordUpdateIn, GrowthPhotoOut,
                      PersonalizedCarePlanIn, PersonalizedCarePlanOut, AIConversationOut, AIConversationMessageOut, PlantAdminIn, PlantAdminOut,
                      WeatherAffectedTaskOut, WeatherDayOut, WeatherOverviewOut, WeatherRiskOut, WxacodeIn, WxacodeOut,
                      GardenPlanGenerateIn, GardenPlanGenerateOut, GardenPlanOut, GardenPlanSummaryOut,
                      GardenPlanApplyOut, GardenPlanApplyStatusOut,
                      PlantCostOut, PlantCostIn, PlantPairRuleOut, PlantPairRuleIn, PlantPairRuleUpdateIn,
                      CareStatsPlantOut, CareStatsTypeOut, CareStageCountOut, CareStatsOut, NextTaskOut, WeatherFactorOut, TaskAdjustmentOut, TaskAdjustmentBrief, CareSavingsOut, RecognitionImageOut, RecognitionJobOut, DiagnosisIn, DiagnosisOut, DiagnosisCandidateOut, DiagnosisFollowupOut, DiagnosisReviewIn)
from .services import garden_planner, garden_data, growth_stage, task_planner, weather_factors, vision_diagnosis

router = APIRouter(prefix="/api/v1")


@router.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(select(1)); return {"status": "ok", "database": "mysql"}


@router.post("/auth/dev-login", response_model=TokenOut)
def dev_login(data: DevLoginIn, db: Session = Depends(get_db)):
    if not get_settings().wechat_mock_login: raise HTTPException(404, "开发登录已关闭")
    user = db.scalar(select(User).where(User.openid == "dev-openid-001"))
    if not user:
        user = User(openid="dev-openid-001", nickname=data.nickname); db.add(user); db.commit(); db.refresh(user)
    return TokenOut(access_token=create_token(str(user.id), "user"), user_id=user.id, is_new_user=False)


@router.post("/auth/wechat-login", response_model=TokenOut)
async def wechat_login(data: WechatLoginIn, db: Session = Depends(get_db)):
    settings = get_settings()
    if not settings.wechat_app_id or not settings.wechat_app_secret:
        raise HTTPException(503, "微信登录尚未配置：请在 .env 填写 WECHAT_APP_ID 和 WECHAT_APP_SECRET")
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get("https://api.weixin.qq.com/sns/jscode2session", params={
                "appid": settings.wechat_app_id, "secret": settings.wechat_app_secret,
                "js_code": data.code, "grant_type": "authorization_code"})
            response.raise_for_status(); payload = response.json()
    except (httpx.RequestError, httpx.HTTPStatusError, ValueError):
        raise HTTPException(502, "连接微信登录服务失败，请稍后重试")
    openid = payload.get("openid")
    if not openid:
        raise HTTPException(401, f"微信登录凭证无效（错误码：{payload.get('errcode', 'unknown')}），请重新登录")
    user = db.scalar(select(User).where(User.openid == openid))
    is_new_user = user is None
    if not user:
        user = User(openid=openid, nickname=data.nickname or "微信用户", avatar_url=data.avatar_url); db.add(user)
    else:
        if data.nickname: user.nickname = data.nickname
        if data.avatar_url: user.avatar_url = data.avatar_url
    db.commit(); db.refresh(user)
    return TokenOut(access_token=create_token(str(user.id), "user"), user_id=user.id, is_new_user=is_new_user)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user


@router.put("/me", response_model=UserOut)
def update_me(data: UserUpdateIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if data.nickname: user.nickname = data.nickname
    if data.avatar_url: user.avatar_url = data.avatar_url
    db.commit(); db.refresh(user)
    return user


@router.post("/me/avatar", response_model=UserOut)
async def upload_avatar(file: UploadFile = File(...), user: User = Depends(current_user), db: Session = Depends(get_db)):
    if file.content_type not in ("image/jpeg", "image/png", "image/jpg"):
        raise HTTPException(400, "只支持 JPG/PNG 图片")
    content = await file.read()
    if len(content) > 3 * 1024 * 1024:
        raise HTTPException(400, "图片不能超过 3MB")
    ext = "png" if file.content_type == "image/png" else "jpg"
    filename = f"avatar_{user.id}_{int(datetime.now().timestamp())}.{ext}"
    upload_dir = Path(get_settings().upload_dir) / "avatars"
    upload_dir.mkdir(parents=True, exist_ok=True)
    (upload_dir / filename).write_bytes(content)
    user.avatar_url = f"/uploads/avatars/{filename}"
    db.commit(); db.refresh(user)
    return user


@router.get("/plants", response_model=list[PlantListOut])
def plants(q: str | None = Query(None), db: Session = Depends(get_db)):
    stmt = select(PlantSpecies).where(PlantSpecies.status == "published")
    if q: stmt = stmt.where(PlantSpecies.common_name.like(f"%{q}%"))
    items = list(db.scalars(stmt.order_by(PlantSpecies.id)).all())
    cards = {card.species_id: card for card in db.scalars(
        select(PlantRecommendationCard).where(PlantRecommendationCard.species_id.in_([item.id for item in items]))
    ).all()} if items else {}
    return [PlantListOut.model_validate(item).model_copy(update={
        "light_care": cards[item.id].light_care if item.id in cards else None,
        "image_key": cards[item.id].image_key if item.id in cards else None
    }) for item in items]


@router.get("/plants/{plant_id}", response_model=PlantListOut)
def plant_detail(plant_id: int, db: Session = Depends(get_db)):
    item = db.get(PlantSpecies, plant_id)
    if not item or item.status != "published": raise HTTPException(404, "植物不存在")
    card = db.get(PlantRecommendationCard, plant_id)
    return PlantListOut.model_validate(item).model_copy(update={
        "image_key": card.image_key if card else None
    })


@router.get("/plants/{plant_id}/recommendation-card", response_model=RecommendationCard)
def plant_recommendation_card(plant_id: int, user: User | None = Depends(current_user_optional), db: Session = Depends(get_db)):
    plant = db.get(PlantSpecies, plant_id)
    if not plant or plant.status != "published": raise HTTPException(404, "植物不存在")
    content = db.get(PlantRecommendationCard, plant_id)
    detail = None; answers = None; params = _algorithm_parameters(db)
    if user:
        profile = db.scalar(select(RecommendationProfile).where(RecommendationProfile.user_id == user.id))
        if profile:
            answers = profile.answers
            weights = {q.code: float(q.weight) for q in db.scalars(select(QuestionnaireQuestion).where(QuestionnaireQuestion.enabled == True)).all()}
            detail = _score_plant(answers, plant, params, weights)
    return _card(90, plant, ["来自 PlantMate 植物知识库"], False, content, detail, answers, params)


_IMAGE_MAP = {1: "pothos", 2: "spider", 5: "monstera", 8: "money-tree"}


def _sync_plant_stage(db: Session, plant: UserPlant, species: PlantSpecies | None, now: datetime | None = None, commit: bool = True) -> dict:
    """按当前日期同步生长阶段；仅阶段变化时回写 growth_stage/stage_started_at，不动其他字段。"""
    now = now or datetime.now()
    result = growth_stage.compute_stage(plant, species, now)
    changed = False
    if plant.growth_stage != result["stage"]:
        plant.growth_stage = result["stage"]
        plant.stage_started_at = now
        changed = True
    elif plant.stage_started_at is None:
        plant.stage_started_at = plant.created_at or now
        changed = True
    if changed and commit:
        db.commit()
    return result


def _build_user_plant_out(db: Session, p: UserPlant) -> UserPlantOut:
    species_name = None
    image_key = "plant-default"
    water_interval_min_days = None
    water_interval_max_days = None
    fertilizer_frequency = "生长期每 3–4 周施一次薄肥，秋冬减少或暂停"
    personal_plan = db.scalar(select(PersonalizedCarePlan).where(PersonalizedCarePlan.user_plant_id == p.id))
    species = None
    if p.species_id:
        species = db.get(PlantSpecies, p.species_id)
        if species:
            species_name = species.common_name
            water_interval_min_days = species.water_interval_min_days
            water_interval_max_days = species.water_interval_max_days
            content = db.get(PlantRecommendationCard, p.species_id)
            image_key = content.image_key if content else _IMAGE_MAP.get(p.species_id, "plant-default")
            if species.family_name in ("Cactaceae", "Crassulaceae", "Asphodelaceae"):
                fertilizer_frequency = "春夏每 4–6 周施一次低浓度肥，休眠期暂停"
    species_name = species_name or p.custom_species_name or "自定义植物"
    care_days = max(0, (datetime.now().date() - p.created_at.date()).days)
    stage = _sync_plant_stage(db, p, species, commit=True)
    return UserPlantOut(
        id=p.id, species_id=p.species_id, species_name=species_name, nickname=p.nickname,
        location_name=p.location_name, acquired_on=p.acquired_on, health_status=p.health_status,
        archived=p.archived, created_at=p.created_at, photo_url=p.photo_url, image_key=image_key,
        reminder_enabled=p.reminder_enabled, care_days=care_days,
        water_interval_min_days=water_interval_min_days, water_interval_max_days=water_interval_max_days,
        fertilizer_frequency=fertilizer_frequency,
        personalized_care=personal_plan is not None,
        growth_stage=stage["stage"], stage_label=stage["label"], stage_tip=stage["tip"],
        stage_started_at=p.stage_started_at, last_health_check_at=p.last_health_check_at,
    )


@router.get("/me/plants", response_model=list[UserPlantOut])
def my_plants(user: User = Depends(current_user), db: Session = Depends(get_db)):
    items = list(db.scalars(
        select(UserPlant).where(UserPlant.user_id == user.id, UserPlant.archived == False)
        .order_by(UserPlant.created_at.desc())
    ).all())
    return [_build_user_plant_out(db, p) for p in items]


def _overdue_payload(task: CareTask, now: datetime) -> dict:
    """按 status + scheduled_at 判定逾期并生成提示文案。"""
    if task.status not in ("pending", "postponed"):
        return {"is_overdue": False, "overdue_days": 0, "catch_up_hint": ""}
    today = now.date()
    scheduled_date = task.scheduled_at.date()
    overdue_days = (today - scheduled_date).days
    if overdue_days <= 0:
        return {"is_overdue": False, "overdue_days": 0, "catch_up_hint": ""}
    hints = {
        "watering": f"已逾期 {overdue_days} 天，建议先摸土再浇透",
        "fertilizing": f"已逾期 {overdue_days} 天，建议按当前生长阶段决定是否补肥",
        "pruning": f"已逾期 {overdue_days} 天，建议先清理枯黄叶并整理株形",
        "repotting": f"已逾期 {overdue_days} 天，建议先检查根系与盆土再决定是否换盆",
        "setup": f"已逾期 {overdue_days} 天，建议尽快确认摆放位置的光照与通风",
    }
    return {"is_overdue": True, "overdue_days": overdue_days,
            "catch_up_hint": hints.get(task.care_type, f"已逾期 {overdue_days} 天，建议今天补做或跳过本次")}


def _latest_adjustment_map(db: Session, task_ids: list[int]) -> dict[int, TaskAdjustment]:
    """返回每个任务最近一条未撤回的 adjustment（created_at desc, id desc 取首条）。"""
    if not task_ids:
        return {}
    rows = db.scalars(select(TaskAdjustment).where(
        TaskAdjustment.task_id.in_(task_ids), TaskAdjustment.reverted_at.is_(None)
    ).order_by(TaskAdjustment.created_at.desc(), TaskAdjustment.id.desc())).all()
    result: dict[int, TaskAdjustment] = {}
    for adj in rows:
        if adj.task_id not in result:
            result[adj.task_id] = adj
    return result


def _task_item(task: CareTask, now: datetime, adjustment: TaskAdjustment | None = None) -> TaskItem:
    base = TaskItem.model_validate(task)
    payload = _overdue_payload(task, now)
    if adjustment is not None and task.status in ("pending", "postponed"):
        payload["adjustment"] = TaskAdjustmentBrief(
            adjustment_id=adjustment.id, factor_type=adjustment.factor_type, reason=adjustment.reason,
            before_at=adjustment.before_at, after_at=adjustment.after_at,
        )
    return base.model_copy(update=payload)


@router.get("/me/plants/{plant_id}/tasks", response_model=list[TaskItem])
def plant_tasks(plant_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    plant = db.scalar(select(UserPlant).where(UserPlant.id == plant_id, UserPlant.user_id == user.id))
    if not plant: raise HTTPException(404, "植物不存在")
    tasks = list(db.scalars(
        select(CareTask).where(CareTask.user_plant_id == plant_id, CareTask.status != "cancelled").order_by(CareTask.scheduled_at)
    ).all())
    now = datetime.now()
    adj_map = _latest_adjustment_map(db, [t.id for t in tasks])
    return [_task_item(t, now, adj_map.get(t.id)) for t in tasks]


@router.post("/me/plants/{plant_id}/stage/refresh", response_model=UserPlantOut)
def refresh_plant_stage(plant_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    plant = db.scalar(select(UserPlant).where(UserPlant.id == plant_id, UserPlant.user_id == user.id))
    if not plant: raise HTTPException(404, "植物不存在")
    species = db.get(PlantSpecies, plant.species_id) if plant.species_id else None
    _sync_plant_stage(db, plant, species, commit=True)
    return _build_user_plant_out(db, plant)


@router.post("/me/plants/{plant_id}/tasks/regenerate")
def regenerate_plant_tasks(plant_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    plant = db.scalar(select(UserPlant).where(UserPlant.id == plant_id, UserPlant.user_id == user.id))
    if not plant: raise HTTPException(404, "植物不存在")
    species = db.get(PlantSpecies, plant.species_id) if plant.species_id else None
    _sync_plant_stage(db, plant, species, commit=False)
    result = task_planner.regenerate_plant_tasks(db, plant, species)
    db.commit()
    return {
        "plant_id": plant.id,
        "stage": result["stage"],
        "stage_label": result["stage_label"],
        "removed": result["removed"],
        "created": result["created_total"],
        "setup_created": result["setup_created"],
        "by_type": result["by_type"],
    }


@router.put("/me/plants/{plant_id}/reminder", response_model=UserPlantOut)
def update_plant_reminder(plant_id: int, data: PlantReminderIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    plant = db.scalar(select(UserPlant).where(UserPlant.id == plant_id, UserPlant.user_id == user.id))
    if not plant: raise HTTPException(404, "植物不存在")
    plant.reminder_enabled = data.reminder_enabled
    db.commit(); db.refresh(plant)
    return _build_user_plant_out(db, plant)


@router.get("/me/plants/{plant_id}/personal-care", response_model=PersonalizedCarePlanOut)
def get_personal_care(plant_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    plant = db.scalar(select(UserPlant).where(UserPlant.id == plant_id, UserPlant.user_id == user.id))
    if not plant: raise HTTPException(404, "植物不存在")
    plan = db.scalar(select(PersonalizedCarePlan).where(PersonalizedCarePlan.user_plant_id == plant_id))
    if not plan: return PersonalizedCarePlanOut(enabled=False)
    return PersonalizedCarePlanOut(enabled=True, watering_days=plan.watering_days, fertilizing_days=plan.fertilizing_days,
                                   pruning_days=plan.pruning_days, repotting_days=plan.repotting_days)


@router.put("/me/plants/{plant_id}/personal-care", response_model=PersonalizedCarePlanOut)
def save_personal_care(plant_id: int, data: PersonalizedCarePlanIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    plant = db.scalar(select(UserPlant).where(UserPlant.id == plant_id, UserPlant.user_id == user.id))
    if not plant: raise HTTPException(404, "植物不存在")
    if not any((data.watering_days, data.fertilizing_days, data.pruning_days, data.repotting_days)):
        raise HTTPException(400, "请至少设置一项养护周期")
    plan = db.scalar(select(PersonalizedCarePlan).where(PersonalizedCarePlan.user_plant_id == plant_id))
    if not plan:
        plan = PersonalizedCarePlan(user_plant_id=plant_id); db.add(plan)
    for key, value in data.model_dump().items(): setattr(plan, key, value)
    db.execute(delete(CareTask).where(CareTask.user_plant_id == plant_id, CareTask.status.in_(("pending", "postponed"))))
    db.flush()
    species = db.get(PlantSpecies, plant.species_id) if plant.species_id else None
    task_planner.plan_for(db, plant, species, plan=plan, include_setup=False)
    db.commit()
    return PersonalizedCarePlanOut(enabled=True, **data.model_dump())


@router.delete("/me/plants/{plant_id}/personal-care", status_code=204)
def delete_personal_care(plant_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    plant = db.scalar(select(UserPlant).where(UserPlant.id == plant_id, UserPlant.user_id == user.id))
    if not plant: raise HTTPException(404, "植物不存在")
    plan = db.scalar(select(PersonalizedCarePlan).where(PersonalizedCarePlan.user_plant_id == plant_id))
    if plan: db.delete(plan)
    db.execute(delete(CareTask).where(CareTask.user_plant_id == plant_id, CareTask.status.in_(("pending", "postponed"))))
    species = db.get(PlantSpecies, plant.species_id) if plant.species_id else None
    db.commit()
    if species: _generate_care_tasks(db, plant, species)
    else: _generate_generic_care_tasks(db, plant)
    return Response(status_code=204)


def _generate_care_tasks(db: Session, user_plant: UserPlant, species: PlantSpecies) -> None:
    task_planner.plan_for(db, user_plant, species, plan=None)
    db.commit()


def _generate_generic_care_tasks(db: Session, user_plant: UserPlant) -> None:
    task_planner.plan_for(db, user_plant, None, plan=None)
    db.commit()


def _setup_instruction(user_plant: UserPlant, species: PlantSpecies) -> str:
    """将知识库光照等级转成用户可执行的首次摆放任务。"""
    return task_planner.setup_instruction(user_plant, species)


@router.post("/me/plants", response_model=UserPlantOut, status_code=201)
def create_user_plant(data: UserPlantCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    species = None
    species_id = data.species_id
    if species_id:
        species = db.get(PlantSpecies, species_id)
        if not species: raise HTTPException(400, "植物种类不存在")
    elif data.custom_species_name:
        species = db.scalar(select(PlantSpecies).where(
            PlantSpecies.status == "published",
            PlantSpecies.common_name.like(f"%{data.custom_species_name.strip()}%"),
        ))
        if species: species_id = species.id

    if species_id:
        existing = db.scalar(select(UserPlant).where(
            UserPlant.user_id == user.id, UserPlant.species_id == species_id, UserPlant.archived == False))
        if existing:
            return _build_user_plant_out(db, existing)

    item = _create_user_plant_record(db, user.id, species_id, data.nickname, data.location_name,
                                      acquired_on=data.acquired_on, custom_species_name=None if species else data.custom_species_name)
    return _build_user_plant_out(db, item)


def _create_user_plant_record(db: Session, user_id: int, species_id: int | None, nickname: str,
                              location_name: str, acquired_on=None, custom_species_name: str | None = None,
                              source_scheme_id: int | None = None) -> UserPlant:
    """内部建档：创建 UserPlant + 生成养护任务（供 POST /me/plants 与方案 apply 复用）。"""
    species = db.get(PlantSpecies, species_id) if species_id else None
    item = UserPlant(
        user_id=user_id, species_id=species_id, nickname=nickname,
        location_name=location_name, acquired_on=acquired_on,
        custom_species_name=custom_species_name,
        source_scheme_id=source_scheme_id,
        growth_stage="settling", stage_started_at=datetime.now(), last_health_check_at=None,
    )
    db.add(item); db.commit(); db.refresh(item)
    if species:
        _generate_care_tasks(db, item, species)
    else:
        _generate_generic_care_tasks(db, item)
    return item


@router.post("/me/plants/{plant_id}/photo", response_model=UserPlantOut)
async def upload_plant_photo(plant_id: int, file: UploadFile = File(...), user: User = Depends(current_user), db: Session = Depends(get_db)):
    plant = db.scalar(select(UserPlant).where(UserPlant.id == plant_id, UserPlant.user_id == user.id))
    if not plant: raise HTTPException(404, "植物不存在")
    if file.content_type not in ("image/jpeg", "image/png", "image/jpg"):
        raise HTTPException(400, "只支持 JPG/PNG 图片")
    content = await file.read()
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(400, "图片不能超过 5MB")
    ext = "png" if file.content_type == "image/png" else "jpg"
    filename = f"user_plant_{plant.id}_{int(datetime.now().timestamp())}.{ext}"
    upload_dir = Path(get_settings().upload_dir) / "plants"
    upload_dir.mkdir(parents=True, exist_ok=True)
    (upload_dir / filename).write_bytes(content)
    plant.photo_url = f"/uploads/plants/{filename}"
    db.commit(); db.refresh(plant)
    return _build_user_plant_out(db, plant)


def _stage_label(stage: str) -> str:
    return {"settling": "缓苗期", "growing": "生长期", "dormant": "休眠期", "flowering": "花期"}.get(stage, "")


def _growth_record_out(rec: PlantGrowthRecord) -> GrowthRecordOut:
    return GrowthRecordOut(
        id=rec.id, record_date=rec.record_date, photo_url=rec.photo_url, height_cm=rec.height_cm,
        note=rec.note, stage=rec.stage or "", stage_label=_stage_label(rec.stage or ""), created_at=rec.created_at,
    )


def _ensure_owned_plant(db: Session, plant_id: int, user: User) -> UserPlant:
    plant = db.scalar(select(UserPlant).where(UserPlant.id == plant_id, UserPlant.user_id == user.id))
    if not plant:
        raise HTTPException(404, "植物不存在")
    return plant


@router.post("/me/plants/{plant_id}/growth-photo", response_model=GrowthPhotoOut)
async def upload_growth_photo(plant_id: int, file: UploadFile = File(...), user: User = Depends(current_user), db: Session = Depends(get_db)):
    _ensure_owned_plant(db, plant_id, user)
    if file.content_type not in ("image/jpeg", "image/png", "image/jpg"):
        raise HTTPException(400, "只支持 JPG/PNG 图片")
    content = await file.read()
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(400, "图片不能超过 5MB")
    ext = "png" if file.content_type == "image/png" else "jpg"
    filename = f"growth_{plant_id}_{int(datetime.now().timestamp() * 1000)}.{ext}"
    upload_dir = Path(get_settings().upload_dir) / "growth"
    upload_dir.mkdir(parents=True, exist_ok=True)
    (upload_dir / filename).write_bytes(content)
    return GrowthPhotoOut(url=f"/uploads/growth/{filename}")


@router.post("/me/plants/{plant_id}/growth-records", response_model=GrowthRecordOut, status_code=201)
def create_growth_record(plant_id: int, data: GrowthRecordIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    plant = _ensure_owned_plant(db, plant_id, user)
    record_date = data.record_date or date.today()
    if record_date > date.today():
        raise HTTPException(400, "记录日期不能晚于今天")
    if record_date < plant.created_at.date():
        raise HTTPException(400, "记录日期不能早于植物建档日期")
    photo_url = (data.photo_url or "").strip() or None
    if photo_url is not None:
        import re
        if not re.match(r"^/uploads/growth/[A-Za-z0-9_.-]+$", photo_url):
            raise HTTPException(400, "照片地址不合法")
    height_cm = data.height_cm
    if height_cm is not None:
        if not (0 <= height_cm <= 1000):
            raise HTTPException(400, "株高需在 0-1000 之间")
        height_cm = round(height_cm, 1)
    note = (data.note or "").strip() or None
    if note is not None and len(note) > 200:
        raise HTTPException(400, "备注不能超过 200 字")
    species = db.get(PlantSpecies, plant.species_id) if plant.species_id else None
    stage = _sync_plant_stage(db, plant, species, commit=False)["stage"]
    rec = PlantGrowthRecord(
        user_id=user.id, user_plant_id=plant_id, record_date=record_date,
        photo_url=photo_url, height_cm=height_cm, note=note, stage=stage,
    )
    db.add(rec); db.commit(); db.refresh(rec)
    return _growth_record_out(rec)


@router.get("/me/plants/{plant_id}/growth-records", response_model=list[GrowthRecordOut])
def list_growth_records(plant_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _ensure_owned_plant(db, plant_id, user)
    records = list(db.scalars(select(PlantGrowthRecord).where(
        PlantGrowthRecord.user_plant_id == plant_id, PlantGrowthRecord.user_id == user.id)
        .order_by(PlantGrowthRecord.record_date.desc(), PlantGrowthRecord.created_at.desc(), PlantGrowthRecord.id.desc())).all())
    return [_growth_record_out(r) for r in records]


@router.put("/me/plants/{plant_id}/growth-records/{record_id}", response_model=GrowthRecordOut)
def update_growth_record(plant_id: int, record_id: int, data: GrowthRecordUpdateIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    plant = _ensure_owned_plant(db, plant_id, user)
    rec = db.scalar(select(PlantGrowthRecord).where(
        PlantGrowthRecord.id == record_id, PlantGrowthRecord.user_plant_id == plant_id, PlantGrowthRecord.user_id == user.id))
    if not rec:
        raise HTTPException(404, "记录不存在")
    if data.record_date > date.today():
        raise HTTPException(400, "记录日期不能晚于今天")
    if data.record_date < plant.created_at.date():
        raise HTTPException(400, "记录日期不能早于植物建档日期")
    height_cm = data.height_cm
    if height_cm is not None:
        if not (0 <= height_cm <= 1000):
            raise HTTPException(400, "株高需在 0-1000 之间")
        height_cm = round(height_cm, 1)
    note = (data.note or "").strip() or None
    if note is not None and len(note) > 200:
        raise HTTPException(400, "备注不能超过 200 字")
    rec.record_date = data.record_date
    rec.height_cm = height_cm
    rec.note = note
    db.commit(); db.refresh(rec)
    return _growth_record_out(rec)


@router.delete("/me/plants/{plant_id}/growth-records/{record_id}", status_code=204)
def delete_growth_record(plant_id: int, record_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _ensure_owned_plant(db, plant_id, user)
    rec = db.scalar(select(PlantGrowthRecord).where(
        PlantGrowthRecord.id == record_id, PlantGrowthRecord.user_plant_id == plant_id, PlantGrowthRecord.user_id == user.id))
    if not rec:
        raise HTTPException(404, "记录不存在")
    if rec.photo_url and rec.photo_url.startswith("/uploads/growth/"):
        try:
            file_path = Path(get_settings().upload_dir) / "growth" / Path(rec.photo_url).name
            if file_path.exists():
                file_path.unlink()
        except OSError:
            pass
    db.delete(rec); db.commit()
    return Response(status_code=204)


@router.delete("/me/plants/{plant_id}", status_code=204)
def remove_user_plant(plant_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    plant = db.scalar(select(UserPlant).where(UserPlant.id == plant_id, UserPlant.user_id == user.id))
    if not plant: raise HTTPException(404, "植物不存在")
    plant.archived = True
    db.execute(delete(CareTask).where(CareTask.user_plant_id == plant_id, CareTask.status.in_(("pending", "postponed"))))
    db.commit()
    return Response(status_code=204)


@router.put("/me/plants/{plant_id}", response_model=UserPlantOut)
def update_user_plant(plant_id: int, data: UserPlantUpdateIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    plant = db.scalar(select(UserPlant).where(UserPlant.id == plant_id, UserPlant.user_id == user.id))
    if not plant: raise HTTPException(404, "植物不存在")
    if data.nickname is not None: plant.nickname = data.nickname
    if data.location_name is not None: plant.location_name = data.location_name
    db.commit(); db.refresh(plant)
    return _build_user_plant_out(db, plant)


@router.get("/me/tasks", response_model=list[TaskGroupOut])
def my_tasks(days: int | None = Query(None, ge=0, le=365), user: User = Depends(current_user), db: Session = Depends(get_db)):
    today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    today_end = datetime.now().replace(hour=23, minute=59, second=59, microsecond=0)
    # days 缺省时维持原口径（仅截至今天）；全局养护日历传 days=30 可把时间窗口放宽到未来
    upper = today_end + timedelta(days=days or 0)
    stmt = (
        select(CareTask)
        .join(UserPlant)
        .where(
            UserPlant.user_id == user.id,
            UserPlant.archived == False,
            CareTask.status != "cancelled",
            CareTask.scheduled_at <= upper,
            or_(CareTask.status.in_(("pending", "postponed")), CareTask.scheduled_at >= today_start),
        )
        .order_by(CareTask.scheduled_at)
    )
    tasks = list(db.scalars(stmt).all())
    # 清理早期版本可能生成的重复任务：同一植物、同一天、同一操作只保留一条；
    # 已完成任务优先，避免用户已完成的记录被未完成副本覆盖。
    deduped: dict[tuple[int, str, object], CareTask] = {}
    duplicate_ids: list[int] = []
    priority = {"completed": 3, "pending": 2, "postponed": 2, "skipped": 1, "cancelled": 0}
    for task in tasks:
        key = (task.user_plant_id, task.care_type, task.scheduled_at.date())
        old = deduped.get(key)
        if not old:
            deduped[key] = task
        elif priority.get(task.status, 0) > priority.get(old.status, 0):
            duplicate_ids.append(old.id); deduped[key] = task
        else:
            duplicate_ids.append(task.id)
    if duplicate_ids:
        db.execute(delete(CareTask).where(CareTask.id.in_(duplicate_ids)))
        db.commit()
    tasks = list(deduped.values())
    if not tasks:
        return []
    plant_ids = {t.user_plant_id for t in tasks}
    plants_map = {p.id: p for p in db.scalars(select(UserPlant).where(UserPlant.id.in_(plant_ids))).all()}
    contents = _contents(db, [p.species_id for p in plants_map.values() if p.species_id])
    # 将旧版本笼统的首次摆放提醒升级为该品种可执行的光照与位置说明。
    setup_updated = False
    for task in tasks:
        plant = plants_map.get(task.user_plant_id)
        if task.care_type == "setup" and task.status in ("pending", "postponed") and plant and plant.species_id:
            species = db.get(PlantSpecies, plant.species_id)
            if species:
                note = _setup_instruction(plant, species)
                if task.note != note:
                    task.note = note; setup_updated = True
    if setup_updated: db.commit()
    adj_map = _latest_adjustment_map(db, [t.id for t in tasks])
    groups: dict[int, TaskGroupOut] = {}
    now = datetime.now()
    for task in tasks:
        plant = plants_map.get(task.user_plant_id)
        if not plant: continue
        if plant.id not in groups:
            content = contents.get(plant.species_id) if plant.species_id else None
            image_key = content.image_key if content else _IMAGE_MAP.get(plant.species_id, "plant-default")
            groups[plant.id] = TaskGroupOut(user_plant_id=plant.id, nickname=plant.nickname, image_key=image_key, tasks=[])
        groups[plant.id].tasks.append(_task_item(task, now, adj_map.get(task.id)))
    for group in groups.values():
        group.overdue_count = sum(1 for t in group.tasks if t.is_overdue)
    return list(groups.values())


@router.get("/me/care/stats", response_model=CareStatsOut)
def care_stats(user: User = Depends(current_user), db: Session = Depends(get_db)):
    now = datetime.now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    today_end = now.replace(hour=23, minute=59, second=59, microsecond=0)
    window_start = today_start - timedelta(days=29)

    plants = list(db.scalars(select(UserPlant).where(UserPlant.user_id == user.id, UserPlant.archived == False).order_by(UserPlant.id)).all())
    plant_ids = [p.id for p in plants]
    plant_map = {p.id: p for p in plants}
    species_map = {p.species_id: db.get(PlantSpecies, p.species_id) for p in plants if p.species_id} if any(p.species_id for p in plants) else {}
    contents = _contents(db, [p.species_id for p in plants if p.species_id])

    # 窗口任务集合
    window_tasks: list[CareTask] = []
    if plant_ids:
        window_tasks = list(db.scalars(select(CareTask).where(
            CareTask.user_plant_id.in_(plant_ids),
            CareTask.status != "cancelled",
            CareTask.scheduled_at >= window_start,
            CareTask.scheduled_at <= today_end,
        )).all())

    due_count = len(window_tasks)
    completed_count = sum(1 for t in window_tasks if t.status == "completed")
    skipped_count = sum(1 for t in window_tasks if t.status == "skipped")
    completion_rate = 0.0 if due_count == 0 else round(100 * completed_count / due_count, 1)

    # streak：全部非归档植物 completed 任务的完成日期集合
    completed_dates: set = set()
    if plant_ids:
        all_completed = list(db.scalars(select(CareTask).where(
            CareTask.user_plant_id.in_(plant_ids), CareTask.status == "completed")).all())
        for t in all_completed:
            d = (t.completed_at or t.scheduled_at).date()
            if d <= now.date():
                completed_dates.add(d)
    streak_days = 0
    today_date = now.date()
    if today_date in completed_dates:
        cursor = today_date
        while cursor in completed_dates:
            streak_days += 1
            cursor -= timedelta(days=1)
    elif (today_date - timedelta(days=1)) in completed_dates:
        cursor = today_date - timedelta(days=1)
        while cursor in completed_dates:
            streak_days += 1
            cursor -= timedelta(days=1)

    # 逾期（不限窗口）
    open_overdue_count = 0
    if plant_ids:
        open_overdue_count = db.scalar(select(func.count()).select_from(CareTask).where(
            CareTask.user_plant_id.in_(plant_ids),
            CareTask.status.in_(("pending", "postponed")),
            CareTask.scheduled_at < today_start,
        )) or 0

    # by_plant（覆盖全部非归档植物）
    due_by_plant: dict[int, int] = {p.id: 0 for p in plants}
    completed_by_plant: dict[int, int] = {p.id: 0 for p in plants}
    for t in window_tasks:
        due_by_plant[t.user_plant_id] = due_by_plant.get(t.user_plant_id, 0) + 1
        if t.status == "completed":
            completed_by_plant[t.user_plant_id] = completed_by_plant.get(t.user_plant_id, 0) + 1
    by_plant = []
    for p in plants:
        due = due_by_plant.get(p.id, 0)
        completed = completed_by_plant.get(p.id, 0)
        if p.species_id:
            content = contents.get(p.species_id)
            image_key = content.image_key if content else _IMAGE_MAP.get(p.species_id, "plant-default")
        else:
            image_key = "plant-default"
        rate = 0.0 if due == 0 else round(100 * completed / due, 1)
        by_plant.append(CareStatsPlantOut(user_plant_id=p.id, nickname=p.nickname, image_key=image_key,
                                          due=due, completed=completed, rate=rate))

    # by_care_type（固定 5 键）
    by_care_type: dict[str, CareStatsTypeOut] = {}
    for care_type in ("watering", "fertilizing", "pruning", "repotting", "setup"):
        subset = [t for t in window_tasks if t.care_type == care_type]
        by_care_type[care_type] = CareStatsTypeOut(due=len(subset), completed=sum(1 for t in subset if t.status == "completed"))

    # stage_summary（固定 4 项，实时 compute_stage）
    stage_order = [("settling", "缓苗期"), ("growing", "生长期"), ("dormant", "休眠期"), ("flowering", "花期")]
    stage_counts = {s: 0 for s, _ in stage_order}
    for p in plants:
        species = species_map.get(p.species_id) if p.species_id else None
        stage = growth_stage.compute_stage(p, species, now)["stage"]
        stage_counts[stage] = stage_counts.get(stage, 0) + 1
    stage_summary = [CareStageCountOut(stage=s, label=l, count=stage_counts[s]) for s, l in stage_order]

    return CareStatsOut(
        window_days=30, due_count=due_count, completed_count=completed_count, skipped_count=skipped_count,
        completion_rate=completion_rate, streak_days=streak_days, open_overdue_count=open_overdue_count,
        by_plant=by_plant, by_care_type=by_care_type, stage_summary=stage_summary,
    )


@router.get("/me/tasks/next", response_model=NextTaskOut | None)
def next_task(user: User = Depends(current_user), db: Session = Depends(get_db)):
    today_end = datetime.now().replace(hour=23, minute=59, second=59, microsecond=999999)
    task = db.scalar(
        select(CareTask).join(UserPlant).where(
            UserPlant.user_id == user.id,
            UserPlant.archived == False,
            CareTask.status.in_(("pending", "postponed")),
            CareTask.scheduled_at > today_end,
        ).order_by(CareTask.scheduled_at.asc(), CareTask.id.asc()).limit(1)
    )
    if not task:
        return None
    plant = db.get(UserPlant, task.user_plant_id)
    days_until = (task.scheduled_at.date() - datetime.now().date()).days
    return NextTaskOut(
        task_id=task.id, user_plant_id=task.user_plant_id, nickname=plant.nickname if plant else "",
        care_type=task.care_type, scheduled_at=task.scheduled_at, days_until=days_until, note=task.note,
    )


@router.get("/me/care/savings", response_model=CareSavingsOut)
def care_savings(user: User = Depends(current_user), db: Session = Depends(get_db)):
    from backend.app.services.dynamic_care import compute_care_savings
    return CareSavingsOut(**compute_care_savings(db, user.id))


def _adjustment_out(adj: TaskAdjustment, task: CareTask, plant: UserPlant) -> TaskAdjustmentOut:
    return TaskAdjustmentOut(
        id=adj.id, task_id=adj.task_id, user_plant_id=adj.user_plant_id, nickname=plant.nickname,
        care_type=task.care_type, factor_type=adj.factor_type, reason=adj.reason,
        before_at=adj.before_at, after_at=adj.after_at, created_at=adj.created_at, reverted_at=adj.reverted_at,
    )


@router.get("/me/tasks/adjustments", response_model=list[TaskAdjustmentOut])
def list_task_adjustments(user: User = Depends(current_user), db: Session = Depends(get_db)):
    since = datetime.now() - timedelta(days=30)
    rows = list(db.scalars(select(TaskAdjustment).join(UserPlant, TaskAdjustment.user_plant_id == UserPlant.id).where(
        UserPlant.user_id == user.id, TaskAdjustment.created_at >= since
    ).order_by(TaskAdjustment.created_at.desc(), TaskAdjustment.id.desc())).all())
    result: list[TaskAdjustmentOut] = []
    for adj in rows:
        task = db.get(CareTask, adj.task_id)
        if not task:
            continue
        plant = db.get(UserPlant, adj.user_plant_id)
        if not plant:
            continue
        result.append(_adjustment_out(adj, task, plant))
    return result


@router.post("/me/tasks/{task_id}/revert-adjustment", response_model=TaskAdjustmentOut)
def revert_task_adjustment(task_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    task = db.scalar(select(CareTask).join(UserPlant).where(CareTask.id == task_id, UserPlant.user_id == user.id).with_for_update())
    if not task:
        raise HTTPException(404, "任务不存在")
    if task.status not in ("pending", "postponed"):
        raise HTTPException(409, "已完成或已跳过的任务不能撤回调整")
    adj = db.scalar(select(TaskAdjustment).where(
        TaskAdjustment.task_id == task_id, TaskAdjustment.reverted_at.is_(None)
    ).order_by(TaskAdjustment.created_at.desc(), TaskAdjustment.id.desc()).limit(1))
    if not adj:
        raise HTTPException(404, "没有可撤回的调整")
    from backend.app.services.dynamic_care import _remove_tag
    task.scheduled_at = adj.before_at
    task.note = _remove_tag(task.note, adj.reason)
    adj.reverted_at = datetime.now()
    db.commit(); db.refresh(adj)
    plant = db.get(UserPlant, adj.user_plant_id)
    return _adjustment_out(adj, task, plant)


@router.post("/me/tasks/{task_id}/complete", response_model=TaskOut)
def complete_task(task_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    task = db.scalar(select(CareTask).join(UserPlant).where(CareTask.id == task_id, UserPlant.user_id == user.id).with_for_update())
    if not task: raise HTTPException(404, "任务不存在")
    if task.status == "completed": return task
    if task.status not in ("pending", "postponed"): raise HTTPException(409, "当前状态不能完成")
    task.status = "completed"; task.completed_at = datetime.now(); db.commit(); db.refresh(task); return task


@router.post("/me/tasks/{task_id}/postpone", response_model=TaskOut)
def postpone_task(task_id: int, data: TaskPostponeIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    task = db.scalar(select(CareTask).join(UserPlant).where(CareTask.id == task_id, UserPlant.user_id == user.id).with_for_update())
    if not task: raise HTTPException(404, "任务不存在")
    if task.status not in ("pending", "postponed"): raise HTTPException(409, "当前状态不能延期")
    task.status = "postponed"; task.scheduled_at = data.scheduled_at
    db.commit(); db.refresh(task); return task


@router.post("/me/tasks/{task_id}/skip", response_model=TaskOut)
def skip_task(task_id: int, data: TaskSkipIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    task = db.scalar(select(CareTask).join(UserPlant).where(CareTask.id == task_id, UserPlant.user_id == user.id).with_for_update())
    if not task: raise HTTPException(404, "任务不存在")
    if task.status not in ("pending", "postponed"): raise HTTPException(409, "当前状态不能跳过")
    task.status = "skipped"
    if data.reason: task.note = data.reason
    db.commit(); db.refresh(task); return task


@router.post("/me/tasks/catch-up", response_model=CatchUpOut)
def catch_up_tasks(data: TaskCatchUpIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if data.strategy not in ("today", "merge", "skip"):
        raise HTTPException(400, "不支持的追赶方式")
    ids = list(dict.fromkeys(data.task_ids))
    if not ids:
        raise HTTPException(400, "请选择要追赶的任务")
    if len(ids) > 50:
        raise HTTPException(400, "一次最多处理 50 条任务")

    tasks = list(db.scalars(
        select(CareTask).join(UserPlant).where(CareTask.id.in_(ids), UserPlant.user_id == user.id).with_for_update()
    ).all())
    found_ids = {t.id for t in tasks}
    if len(found_ids) != len(ids):
        raise HTTPException(404, "任务不存在")

    today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    for t in tasks:
        if t.status not in ("pending", "postponed") or t.scheduled_at >= today_start:
            raise HTTPException(409, "仅逾期任务可以追赶")

    # 按 (user_plant_id, care_type) 分组，组内按 (scheduled_at, id) 升序
    groups: dict[tuple[int, str], list[CareTask]] = {}
    for t in tasks:
        groups.setdefault((t.user_plant_id, t.care_type), []).append(t)
    for k in groups:
        groups[k].sort(key=lambda t: (t.scheduled_at, t.id))

    today_0900 = datetime.now().replace(hour=9, minute=0, second=0, microsecond=0)
    success_ids: list[int] = []
    cancelled_ids: list[int] = []
    unchanged_ids: list[int] = []

    if data.strategy == "skip":
        for t in tasks:
            t.status = "skipped"
            success_ids.append(t.id)
    else:
        for k, group in groups.items():
            if data.strategy == "merge" and len(group) <= 1:
                unchanged_ids.append(group[0].id)
                continue
            keep = group[0]
            keep.scheduled_at = today_0900
            keep.status = "pending"
            success_ids.append(keep.id)
            for t in group[1:]:
                t.status = "cancelled"
                cancelled_ids.append(t.id)

    db.commit()
    return CatchUpOut(strategy=data.strategy, success_ids=success_ids, cancelled_ids=cancelled_ids, unchanged_ids=unchanged_ids)


# ===== 气象风险横幅（7C）=====
_WEATHER_CACHE: dict[str, dict] = {}
_WEATHER_CACHE_TTL = 30 * 60  # 30 分钟
_GEO_COORD_CACHE: dict[str, dict] = {}
_GEO_COORD_CACHE_TTL = 30 * 24 * 60 * 60  # 30 天
_CITY_FALLBACK_COORD: dict[str, tuple[float, float]] = {"南宁": (22.82402, 108.32001)}


def _demo_weather_days() -> tuple[WeatherDayOut, WeatherDayOut]:
    return (
        WeatherDayOut(text="多云", temp_min=22, temp_max=28, wind_level=2, rain_mm=0.0),
        WeatherDayOut(text="小雨", temp_min=18, temp_max=24, wind_level=3, rain_mm=12.0),
    )


def _parse_wind(scale: object) -> int:
    text = str(scale or "0").replace("级", "").strip()
    if "-" in text:
        text = text.split("-")[-1]
    return int(text) if text.isdigit() else 0


def _parse_weather_day(raw: dict) -> WeatherDayOut | None:
    try:
        daytime = raw.get("daytime") or {}
        nighttime = raw.get("nighttime") or {}
        text = (daytime.get("condition") or {}).get("text") or "多云"
        temp_min = int(float(raw.get("temperatureMin", {}).get("value", 0) or 0))
        temp_max = int(float(raw.get("temperatureMax", {}).get("value", 0) or 0))
        day_wind = daytime.get("wind") or {}
        night_wind = nighttime.get("wind") or {}
        wind_level = max(_parse_wind(day_wind.get("scale")), _parse_wind(night_wind.get("scale")))
        day_precip = float((daytime.get("precipitation") or {}).get("amount", {}).get("value", 0) or 0)
        night_precip = float((nighttime.get("precipitation") or {}).get("amount", {}).get("value", 0) or 0)
        rain_mm = day_precip + night_precip
        return WeatherDayOut(
            text=str(text), temp_min=temp_min, temp_max=temp_max,
            wind_level=wind_level, rain_mm=rain_mm,
        )
    except (TypeError, ValueError):
        return None


def _strip_admin_suffix(name: str) -> str:
    for suffix in ("特别行政区", "自治区", "自治州", "地区", "盟", "市", "区", "县"):
        if name.endswith(suffix) and len(name) > len(suffix):
            return name[: -len(suffix)]
    return name


def _geo_city_matches(text: str, loc: dict) -> bool:
    """GeoAPI 对任意字符串会做模糊匹配；按名称/上级名称校验，避免错误城市拿到别的城市天气。"""
    if text.isdigit():
        return True
    name = str(loc.get("name") or "")
    adm2 = str(loc.get("adm2") or "")
    core = _strip_admin_suffix(text)
    for raw in (name, adm2):
        cand = _strip_admin_suffix(raw)
        if not cand:
            continue
        if cand in (text, core) or text in raw or raw in text or cand in core or core in cand:
            return True
    return False


def _resolve_coord(city: str, key: str, base_url: str) -> tuple[float, float] | None:
    """把城市名（或纯数字 LocationID）解析为经纬度；带 30 天进程内缓存。"""
    text = city.strip()
    if not text:
        return None
    now = _time.time()
    cached = _GEO_COORD_CACHE.get(text)
    if cached and cached["expire_ts"] > now:
        return cached["coord"]
    coord: tuple[float, float] | None = None
    try:
        resp = httpx.get(
            f"{base_url}/geo/v2/city/lookup",
            params={"location": text, "range": "cn", "number": 1, "lang": "zh"},
            headers={"X-QW-Api-Key": key},
            timeout=10.0,
        )
        resp.raise_for_status()
        locations = resp.json().get("location") or []
        if locations and _geo_city_matches(text, locations[0]):
            lat = float(locations[0].get("lat") or 0)
            lon = float(locations[0].get("lon") or 0)
            if lat and lon:
                coord = (lat, lon)
    except Exception:
        pass
    if coord is None:
        coord = _CITY_FALLBACK_COORD.get(text)
    if coord is not None:
        _GEO_COORD_CACHE[text] = {"expire_ts": now + _GEO_COORD_CACHE_TTL, "coord": coord}
    return coord


def _fetch_qweather(city: str, key: str) -> tuple[WeatherDayOut, WeatherDayOut] | None:
    settings = get_settings()
    base_url = settings.weather_base_url
    coord = _resolve_coord(city, key, base_url)
    if not coord:
        return None
    lat, lon = coord
    try:
        resp = httpx.get(
            f"{base_url}/weather/v1/daily/{lat}/{lon}",
            params={"days": 2, "lang": "zh"},
            headers={"X-QW-Api-Key": key},
            timeout=10.0,
        )
        resp.raise_for_status()
        daily = resp.json().get("days") or resp.json().get("daily") or []
        if len(daily) < 2:
            return None
        today = _parse_weather_day(daily[0])
        tomorrow = _parse_weather_day(daily[1])
        if today is None or tomorrow is None:
            return None
        return today, tomorrow
    except Exception:
        return None


def _weather_days(city: str, key: str) -> tuple[WeatherDayOut, WeatherDayOut, bool]:
    now = _time.time()
    cached = _WEATHER_CACHE.get(city)
    if cached and cached["expire_ts"] > now:
        return cached["today"], cached["tomorrow"], cached["is_demo"]
    demo_today, demo_tomorrow = _demo_weather_days()
    today, tomorrow, is_demo = demo_today, demo_tomorrow, True
    if key:
        fetched = _fetch_qweather(city, key)
        if fetched:
            today, tomorrow = fetched
            is_demo = False
    _WEATHER_CACHE[city] = {"expire_ts": now + _WEATHER_CACHE_TTL, "today": today, "tomorrow": tomorrow, "is_demo": is_demo}
    return today, tomorrow, is_demo


def _weather_risks(today: WeatherDayOut, tomorrow: WeatherDayOut) -> list[WeatherRiskOut]:
    risks: list[WeatherRiskOut] = []
    if today.rain_mm >= 10 or tomorrow.rain_mm >= 10:
        risks.append(WeatherRiskOut(type="rain", level="warning", title="降雨提醒", desc="降雨，建议把今日/明日浇水任务顺延 1 天", action="把今明两天的浇水任务顺延 1 天，雨后检查盆土排水"))
    if today.temp_max >= 35 or tomorrow.temp_max >= 35:
        risks.append(WeatherRiskOut(type="heat", level="warning", title="高温提醒", desc="高温，注意遮阴并检查盆土干湿", action="把植物移到散射光处避开正午暴晒，清晨适量补水"))
    if today.temp_min <= 5 or tomorrow.temp_min <= 5:
        risks.append(WeatherRiskOut(type="cold", level="warning", title="低温提醒", desc="低温，注意防寒移入室内", action="把植物移入室内或加盖保温，远离窗边冷风口"))
    if today.wind_level >= 6 or tomorrow.wind_level >= 6:
        risks.append(WeatherRiskOut(type="wind", level="warning", title="大风提醒", desc="大风，检查高处花盆固定", action="加固高处花盆或移入室内，检查支架与悬挂绳"))
    return risks


def _affected_tasks(db: Session, user_id: int, today: WeatherDayOut, tomorrow: WeatherDayOut) -> list[WeatherAffectedTaskOut]:
    rain_today = today.rain_mm >= 10
    rain_tomorrow = tomorrow.rain_mm >= 10
    if not rain_today and not rain_tomorrow:
        return []
    now = datetime.now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    tomorrow_start = today_start + timedelta(days=1)
    day_after_start = today_start + timedelta(days=2)
    rows = db.execute(
        select(CareTask, UserPlant.nickname)
        .join(UserPlant, CareTask.user_plant_id == UserPlant.id)
        .where(
            UserPlant.user_id == user_id,
            UserPlant.archived == False,
            CareTask.status == "pending",
            CareTask.care_type == "watering",
            CareTask.scheduled_at >= today_start,
            CareTask.scheduled_at < day_after_start,
        )
        .order_by(CareTask.scheduled_at)
    ).all()
    result: list[WeatherAffectedTaskOut] = []
    for task, nickname in rows:
        if task.scheduled_at < tomorrow_start:
            if not rain_today:
                continue
            day_label, rain_mm = "今天", today.rain_mm
        else:
            if not rain_tomorrow:
                continue
            day_label, rain_mm = "明天", tomorrow.rain_mm
        result.append(WeatherAffectedTaskOut(
            task_id=task.id,
            nickname=nickname,
            action_label="浇水",
            scheduled_at=task.scheduled_at.isoformat(),
            reason=f"{day_label}预计降雨 {rain_mm:.0f}mm，建议顺延 1 天",
        ))
    return result


@router.get("/weather/overview", response_model=WeatherOverviewOut)
def weather_overview(user: User = Depends(current_user), db: Session = Depends(get_db)):
    from backend.app.services.dynamic_care import compute_care_savings
    settings = get_settings()
    # 用户级城市：用户 city > settings.weather_city > 南宁
    setting = db.scalar(select(NotificationSetting).where(NotificationSetting.user_id == user.id))
    user_city = (setting.city or "").strip() if setting and setting.city else ""
    city = user_city or settings.weather_city or "南宁"
    today, tomorrow, is_demo = _weather_days(city, settings.weather_key)
    return WeatherOverviewOut(
        city=city,
        updated_at=datetime.now().isoformat(),
        is_demo=is_demo,
        today=today,
        tomorrow=tomorrow,
        risks=_weather_risks(today, tomorrow),
        affected_tasks=_affected_tasks(db, user.id, today, tomorrow),
        factors=[WeatherFactorOut(**f) for f in weather_factors.compute_factors(
            today, tomorrow, species=None,
            thresholds={"rain_mm": settings.weather_rain_mm, "heat_c": settings.weather_heat_c,
                        "cold_c": settings.weather_cold_c, "wind_level": settings.weather_wind_level},
        )],
        savings=CareSavingsOut(**compute_care_savings(db, user.id)),
    )


# ===== 分享小程序码（7D）=====
_WX_TOKEN_CACHE: dict[str, dict] = {}
_VALID_WXACODE_PAGES = {
    "pages/home/index", "pages/login/index", "pages/questionnaire/index", "pages/environment/index",
    "pages/plant-detail/index", "pages/recommend/index", "pages/plants/index", "pages/add-plant/index",
    "pages/ai-assistant/index", "pages/garden-plan/index", "pages/reminder-settings/index", "pages/care-plan/index",
    "pages/personal-care/index", "pages/edit-profile/index", "pages/profile/index",
}


def _wx_access_token(settings) -> str:
    """获取并缓存微信 access_token（expires_in 减 300 秒，不打印/返回任何密钥）。"""
    appid = settings.wechat_app_id
    secret = settings.wechat_app_secret
    now = _time.time()
    cached = _WX_TOKEN_CACHE.get(appid)
    if cached and cached["expire_ts"] > now:
        return cached["token"]
    try:
        resp = httpx.get(
            "https://api.weixin.qq.com/cgi-bin/token",
            params={"grant_type": "client_credential", "appid": appid, "secret": secret},
            timeout=10.0,
        )
        resp.raise_for_status()
        data = resp.json()
        token = data.get("access_token")
        if not token:
            raise ValueError("missing access_token")
        expires_in = int(data.get("expires_in", 7200))
        _WX_TOKEN_CACHE[appid] = {"token": token, "expire_ts": now + max(60, expires_in - 300)}
        return token
    except Exception:
        raise HTTPException(503, "小程序码生成失败，请稍后重试")


@router.post("/share/wxacode", response_model=WxacodeOut)
def share_wxacode(data: WxacodeIn, user: User = Depends(current_user)):
    settings = get_settings()
    page = (data.page or "pages/home/index").strip()
    scene = (data.scene or "share").strip()
    if not page.startswith("pages/") or page not in _VALID_WXACODE_PAGES:
        raise HTTPException(400, "页面路径不合法")
    if len(scene) > 32:
        raise HTTPException(400, "scene 长度不能超过 32")
    if not settings.wechat_app_id or not settings.wechat_app_secret:
        raise HTTPException(503, "小程序码服务未配置")

    def _download(access_token: str, retried: bool = False) -> tuple[bytes, str] | None:
        try:
            resp = httpx.post(
                "https://api.weixin.qq.com/wxa/getwxacodeunlimit",
                params={"access_token": access_token},
                json={"scene": scene, "page": page, "check_path": False, "env_version": "release", "width": 280},
                timeout=15.0,
            )
        except httpx.HTTPError:
            return None
        content_type = resp.headers.get("content-type", "").lower()
        if "image" in content_type:
            ext = "jpg" if ("jpeg" in content_type or "jpg" in content_type) else "png"
            return resp.content, ext
        try:
            errcode = resp.json().get("errcode")
        except Exception:
            errcode = None
        if errcode in (40001, 40014, 42001) and not retried:
            _WX_TOKEN_CACHE.pop(settings.wechat_app_id, None)
            try:
                new_token = _wx_access_token(settings)
            except HTTPException:
                return None
            return _download(new_token, retried=True)
        return None

    token = _wx_access_token(settings)
    result = _download(token)
    if result is None:
        raise HTTPException(503, "小程序码生成失败，请稍后重试")
    image_bytes, ext = result

    filename = f"wxacode-{uuid.uuid4().hex}.{ext}"
    target = Path(settings.upload_dir) / filename
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(image_bytes)
    return WxacodeOut(image_url=f"/uploads/{filename}")


_LIGHT_RANGES = {
    "low_to_bright_indirect": (1, 3),
    "low_to_medium_indirect": (1, 2),
    "medium_indirect": (2, 2),
    "medium_to_bright_indirect": (2, 3),
    "bright_indirect": (3, 3),
    "bright_indirect_to_sun": (3, 4),
    "bright_light": (3, 3.5),
    "bright_light_to_sun": (3.5, 4),
}
_LIGHT_ANSWER_LEVEL = {"low": 1, "medium": 2, "bright": 3}
_HUMID_LOVING_FAMILIES = set(weather_factors.HUMID_LOVING_FAMILIES)
_TEMPERATURE_ANSWER_VALUE = {"cool": 10, "normal": 16, "warm": 23}
_EXPERIENCE_DIFFICULTY_SCORE = {
    "beginner": {"easy": 16, "medium": 5, "hard": -6},
    "some": {"easy": 8, "medium": 13, "hard": 6},
    "expert": {"easy": 3, "medium": 9, "hard": 16},
}

_DEFAULT_QUESTIONS = [
    ("room","🏡","你想把植物放在哪里？","不同空间的光照与空气流动不一样",[("living","客厅"),("bedroom","卧室"),("balcony","阳台"),("desk","书桌")]),
    ("light","☀️","这个位置的自然光如何？","白天不开灯时观察最准确",[("low","偏暗"),("medium","明亮散射光"),("bright","光线充足")]),
    ("direct_sun","🌤️","每天能晒到多久太阳？","指阳光直接照在叶片上的时间",[("none","几乎没有"),("short","1–3 小时"),("long","4 小时以上")]),
    ("ventilation","💨","空间通风情况怎么样？","空气流通能减少病虫害",[("weak","较封闭"),("normal","一般"),("good","经常通风")]),
    ("experience","🌱","你的养植物经验？","我们会调整推荐难度",[("beginner","第一次养"),("some","养过几盆"),("expert","经验丰富")]),
    ("care_time","⏰","每周愿意花多少时间养护？","诚实回答，植物才能陪你更久",[("little","10 分钟以内"),("medium","10–30 分钟"),("much","30 分钟以上")]),
    ("watering","💧","你通常会怎样浇水？","没有好坏，匹配植物习性最重要",[("forget","经常忘记"),("regular","会定期检查"),("frequent","忍不住常浇")]),
    ("has_pet","🐾","家里有猫或狗吗？","有宠物时优先筛选相对安全的植物",[("yes","有宠物"),("no","没有宠物")]),
    ("temperature","🌡️","室内冬季通常多暖？","低温环境需要选择更耐寒的品种",[("cool","低于 12℃"),("normal","12–18℃"),("warm","18℃以上")]),
    ("preference","🎨","你更喜欢哪类植物？","最后一点，选最让你心动的类型",[("foliage","清新观叶"),("flower","精致开花"),("succulent","可爱多肉"),("any","都可以")]),
]

# 第四代住宅环境题（选择题；本步不参与评分，仅写入环境画像，供 A4 高层强风/护栏硬过滤使用）
_ENVIRONMENT_QUESTIONS = [
    ("floor_level","🏢","你住在第几层？","第四代住宅楼层影响风力与坠落风险",[("low","低楼层（1–6 层）"),("mid","中楼层（7–18 层）"),("high","高楼层（19 层以上）")]),
    ("orientation","🧭","空中花园朝哪个方向？","朝向决定日照时长与强度",[("east","东"),("south","南"),("west","西"),("north","北")]),
    ("wind_exposure","🌬️","阳台/花园风况如何？","高层与开阔位置风更猛",[("weak","较封闭、风小"),("normal","一般"),("strong","开阔、风大")]),
    ("railing_safety","🛡️","护栏与承重情况？","关系到高空坠物与大型盆栽安全",[("fixed","封闭/固定护栏"),("normal","普通栏杆"),("open","开敞无护栏")]),
]
_ENV_FIELD_ENUMS = {
    "floor_level": {"low", "mid", "high"},
    "orientation": {"east", "south", "west", "north"},
    "wind_exposure": {"weak", "normal", "strong"},
    "railing_safety": {"fixed", "normal", "open"},
}
_ENV_QUESTION_CODES = set(_ENV_FIELD_ENUMS)
# 写入 user_environment_answers 的全部字段（10 旧 + 5 新，均存在于 EnvironmentProfile 模型）
_ENV_FIELDS = ("room", "light", "direct_sun", "ventilation", "experience",
               "care_time", "watering", "has_pet", "temperature", "preference",
               "floor_level", "orientation", "wind_exposure", "railing_safety", "garden_area_sqm")
_CORE_QUESTION_WEIGHT = 0.08
_ENV_QUESTION_WEIGHT = 0.05
_ENV_ANSWER_DEFAULTS = {"floor_level": "low", "orientation": "south", "wind_exposure": "normal", "railing_safety": "normal"}

def _ensure_questions(db: Session):
    # 空库：初始化原 10 道核心题（旧题权重基线 0.08）
    if not db.scalar(select(QuestionnaireQuestion.id).limit(1)):
        for order,(code,icon,title,desc,options) in enumerate(_DEFAULT_QUESTIONS,1):
            question=QuestionnaireQuestion(code=code,icon=icon,title=title,description=desc,weight=_CORE_QUESTION_WEIGHT,sort_order=order,enabled=True)
            db.add(question); db.flush()
            for index,(option_code,label) in enumerate(options,1):
                db.add(QuestionnaireOption(question_id=question.id,code=option_code,label=label,sort_order=index,plant_scores={}))
        db.commit()
    # 按 code 幂等追加 4 道住宅环境题（sort_order 接续在核心题之后；重复调用不产生重复题目）
    existing={q.code:q for q in db.scalars(select(QuestionnaireQuestion)).all()}
    next_order=max((q.sort_order for q in existing.values()),default=0)
    added=False
    for code,icon,title,desc,options in _ENVIRONMENT_QUESTIONS:
        if code in existing: continue
        next_order+=1
        question=QuestionnaireQuestion(code=code,icon=icon,title=title,description=desc,weight=_ENV_QUESTION_WEIGHT,sort_order=next_order,enabled=True)
        db.add(question); db.flush()
        for index,(option_code,label) in enumerate(options,1):
            db.add(QuestionnaireOption(question_id=question.id,code=option_code,label=label,sort_order=index,plant_scores={}))
        added=True
    if added:
        # 首次接入住宅题时归一权重：核心 10 题 0.08、住宅 4 题 0.05，启用题权重合计恰为 1.0
        for q in db.scalars(select(QuestionnaireQuestion)).all():
            target=_ENV_QUESTION_WEIGHT if q.code in _ENV_QUESTION_CODES else _CORE_QUESTION_WEIGHT
            if float(q.weight)!=target: q.weight=target
        db.commit()

def _question_payload(db: Session, question: QuestionnaireQuestion):
    options=list(db.scalars(select(QuestionnaireOption).where(QuestionnaireOption.question_id==question.id).order_by(QuestionnaireOption.sort_order)).all())
    return {"id":question.id,"code":question.code,"title":question.title,"description":question.description,"icon":question.icon,
            "weight":float(question.weight),"sort_order":question.sort_order,"enabled":question.enabled,
            "options":[{"id":o.id,"code":o.code,"label":o.label,"sort_order":o.sort_order,"plant_scores":o.plant_scores or {}} for o in options]}

@router.get("/questionnaire/questions")
def questionnaire_questions(db: Session=Depends(get_db)):
    _ensure_questions(db)
    return [_question_payload(db,q) for q in db.scalars(select(QuestionnaireQuestion).where(QuestionnaireQuestion.enabled==True).order_by(QuestionnaireQuestion.sort_order)).all()]

@router.get("/recommendation/config")
def recommendation_public_config(db:Session=Depends(get_db)):
    """供小程序展示与实际推荐一致的非敏感配置。"""
    params=_algorithm_parameters(db)
    return {"result_count":int(params["result_count"])}


_DEFAULT_ALGORITHM_PARAMETERS={"base_score":40,"minimum_score":10,"maximum_score":99,"result_count":5,
 "light_exact":20,"light_near":6,"light_mismatch":-10,"direct_none_strong":-10,"direct_long_suitable":8,
 "experience_matrix":_EXPERIENCE_DIFFICULTY_SCORE,"care_little_low_frequency":10,"care_much_high_frequency":6,
 "watering_forget_drought":10,"watering_forget_thirsty":-12,"watering_frequent_drought":-12,"watering_frequent_thirsty":8,
 "ventilation_good_humid":8,"ventilation_weak_humid":-8,"temperature_match":6,"temperature_mismatch":-4,
 "preference_succulent_match":20,"preference_succulent_mismatch":-8,"preference_flower_match":18,"preference_flower_mismatch":-6,
 "preference_foliage_match":12,"preference_foliage_mismatch":-5,"preference_any":3,
 "floor_wind_low":2,"floor_wind_mid":4,"floor_wind_high":5,"wind_adj_weak":-1,"wind_adj_strong":1,
 "wind_match":10,"wind_mismatch":-8,"orientation_match":8,"orientation_mismatch":-4,
 "load_match":6,"open_railing_max_weight_kg":15}

def _algorithm_parameters(db:Session|None=None):
    if not db:return _DEFAULT_ALGORITHM_PARAMETERS.copy()
    row=db.get(RecommendationAlgorithmConfig,1)
    if not row:row=RecommendationAlgorithmConfig(id=1,parameters=_DEFAULT_ALGORITHM_PARAMETERS.copy());db.add(row);db.commit();db.refresh(row)
    return {**_DEFAULT_ALGORITHM_PARAMETERS,**(row.parameters or {})}


def _plant_tags(plant: PlantSpecies) -> set[str]:
    """读取植物标签集合；兼容 JSON 字符串或列表，解析失败返回空集合。"""
    raw = getattr(plant, "plant_tags", None)
    if raw is None:
        return set()
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except Exception:
            return set()
    if isinstance(raw, (list, tuple, set)):
        return {str(t) for t in raw}
    return set()


def _has_tag(plant: PlantSpecies, tag: str) -> bool:
    return tag in _plant_tags(plant)


def _env_value(answers, key):
    """读取住宅环境答案，缺失/非法值回落到 _ENV_ANSWER_DEFAULTS（与 A3 兜底一致）。"""
    v = answers.get(key)
    return v if v in _ENV_FIELD_ENUMS[key] else _ENV_ANSWER_DEFAULTS[key]


def _env_wind_level(answers, params):
    """住宅风环境等级 = clamp(1,5, 楼层基准 + 风况修正)；默认 low+normal -> 2。"""
    floor = _env_value(answers, "floor_level")
    wind = _env_value(answers, "wind_exposure")
    floor_base = params["floor_wind_low"] if floor == "low" else params["floor_wind_mid"] if floor == "mid" else params["floor_wind_high"]
    wind_adj = params["wind_adj_weak"] if wind == "weak" else params["wind_adj_strong"] if wind == "strong" else 0
    return int(max(1, min(5, float(floor_base) + float(wind_adj))))


def _score_plant(answers,plant,params,weights=None):
    weights=weights or {}; base=float(weights.get("room",.1)); factor=lambda code:float(weights.get(code,base))/base
    if answers.get("has_pet",False) and not plant.pet_safe:return {"excluded":True,"exclude_reason":"家中有宠物，该植物不属于宠物安全植物"}
    env=_env_wind_level(answers,params)
    if plant.safety_level=="restricted":return {"excluded":True,"exclude_reason":"该植物属于受限物种（有毒/高风险），不建议家庭种植"}
    if env>plant.max_floor_level:return {"excluded":True,"exclude_reason":f"该植物最高适用楼层风环境等级为 {plant.max_floor_level}，当前住宅风环境等级为 {env}"}
    if env>=5 and plant.wind_resistance=="weak":return {"excluded":True,"exclude_reason":"高层/强风环境，该植物抗风性偏弱，有倾倒风险"}
    if _env_value(answers,"railing_safety")=="open" and (plant.container_weight_kg or 0)>params["open_railing_max_weight_kg"]:return {"excluded":True,"exclude_reason":"开放护栏且盆栽估重较大，存在高空坠物风险"}
    items=[];reasons=[]
    def add(code,name,value,reason=None):
        weighted=float(value)*factor(code);items.append({"code":code,"name":name,"raw_score":value,"weight":weights.get(code,base),"weighted_score":round(weighted,2)});reason and value>0 and reasons.append(reason)
    low,high=_LIGHT_RANGES.get(plant.light_level,(2,3));level=_LIGHT_ANSWER_LEVEL.get(answers.get("light"),2)
    add("light","自然光照",params["light_exact"] if low<=level<=high else params["light_near"] if min(abs(level-low),abs(level-high))<=1 else params["light_mismatch"],"与你家的光照条件匹配")
    direct=params["direct_none_strong"] if answers.get("direct_sun")=="none" and low>=3 else params["direct_long_suitable"] if answers.get("direct_sun")=="long" and high>=3.5 else 0;add("direct_sun","直射阳光",direct,"适合有充足直射光的位置")
    exp=params["experience_matrix"].get(answers.get("experience","some"),{}).get(plant.difficulty,0);add("experience","经验与难度",exp,"新手也容易照顾" if answers.get("experience")=="beginner" and plant.difficulty=="easy" else None)
    care=params["care_little_low_frequency"] if answers.get("care_time")=="little" and plant.water_interval_min_days>=8 else params["care_much_high_frequency"] if answers.get("care_time")=="much" and getattr(plant,"water_interval_max_days",plant.water_interval_min_days)<=9 else 0;add("care_time","养护时间",care,"养护频率低，省心耐养")
    watering=0
    if answers.get("watering")=="forget":watering=params["watering_forget_drought"] if plant.water_interval_min_days>=10 else params["watering_forget_thirsty"] if getattr(plant,"water_interval_max_days",plant.water_interval_min_days)<=6 else 0
    elif answers.get("watering")=="frequent":watering=params["watering_frequent_drought"] if plant.family_name in ("Cactaceae","Crassulaceae") or plant.water_interval_min_days>=14 else params["watering_frequent_thirsty"] if getattr(plant,"water_interval_max_days",plant.water_interval_min_days)<=9 else 0
    add("watering","浇水习惯",watering,"浇水习惯与你匹配")
    humid=plant.family_name in _HUMID_LOVING_FAMILIES or _has_tag(plant,"humid_loving")
    ventilation=params["ventilation_good_humid"] if humid and answers.get("ventilation")=="good" else params["ventilation_weak_humid"] if humid and answers.get("ventilation")=="weak" else 0;add("ventilation","通风情况",ventilation,"通风条件适合喜湿植物")
    target=_TEMPERATURE_ANSWER_VALUE.get(answers.get("temperature"),16);add("temperature","环境温度",params["temperature_match"] if getattr(plant,"temperature_min",0)<=target<=getattr(plant,"temperature_max",99) else params["temperature_mismatch"])
    succulent=_has_tag(plant,"succulent");flowering=_has_tag(plant,"flowering");pref=answers.get("preference","any")
    pv=params["preference_succulent_match"] if pref=="succulent" and succulent else params["preference_succulent_mismatch"] if pref=="succulent" else params["preference_flower_match"] if pref=="flower" and flowering else params["preference_flower_mismatch"] if pref=="flower" else params["preference_foliage_match"] if pref=="foliage" and not succulent and not flowering else params["preference_foliage_mismatch"] if pref=="foliage" else params["preference_any"]
    add("preference","植物偏好",pv,"符合你的植物类型偏好");add("room","摆放房间",0)
    wind_score=0
    if env>=4:wind_score=params["wind_match"] if plant.wind_resistance=="strong" else params["wind_mismatch"] if plant.wind_resistance=="weak" else 0
    elif env==3:
        res={"strong":3,"medium":2,"weak":1}.get(plant.wind_resistance,2);wind_score=params["wind_match"] if res>=env-1 else params["wind_mismatch"]
    add("wind_exposure","抗风适应",wind_score,"抗风性好，适合高层" if wind_score>0 else None)
    orientation=_env_value(answers,"orientation");orientation_score=0
    if orientation!="south":
        suitable=set((plant.suitable_orientation or "").split(","));orientation_score=params["orientation_match"] if orientation in suitable else params["orientation_mismatch"]
    add("orientation","朝向适应",orientation_score,"朝向匹配" if orientation_score>0 else None)
    load_score=params["load_match"] if _env_value(answers,"railing_safety")=="fixed" and (plant.container_weight_kg or 0)>=params["open_railing_max_weight_kg"] else 0
    add("railing_safety","护栏承重",load_score,"封闭护栏更稳当" if load_score>0 else None)
    raw=float(params["base_score"])+sum(i["weighted_score"] for i in items);final=int(round(max(params["minimum_score"],min(raw,params["maximum_score"]))))
    if answers.get("has_pet"):reasons.append("对猫狗更友好")
    return {"excluded":False,"base_score":params["base_score"],"items":items,"raw_total":round(raw,2),"final_score":final,"reasons":reasons[:3] or ["综合养护条件较为均衡"]}

def _adaptation_fields(detail: dict, answers: dict, plant: PlantSpecies, params=None) -> tuple[list[str], str, int | None]:
    """住宅适配标签/安全说明/适配分；默认答案三项 raw 全 0 时返回空（页面零变化）。"""
    params = params or _algorithm_parameters()
    if detail.get("excluded"):
        return [], f"按你当前住宅环境不建议摆放：{detail.get('exclude_reason','')}", None
    raw: dict[str, int] = {}
    for item in detail.get("items", []):
        if item.get("code") in ("wind_exposure", "orientation", "railing_safety"):
            raw[item["code"]] = item.get("raw_score", 0)
    wind = raw.get("wind_exposure", 0); ori = raw.get("orientation", 0); rail = raw.get("railing_safety", 0)
    if wind == 0 and ori == 0 and rail == 0:
        return [], "", None
    tags: list[str] = []
    if wind > 0: tags.append("抗风适配")
    elif wind < 0: tags.append("抗风偏弱")
    if ori > 0:
        d = {"east":"东","west":"西","north":"北"}.get(_env_value(answers, "orientation"), "")
        tags.append(f"{d}向适宜" if d else "朝向适宜")
    elif ori < 0:
        tags.append("朝向不太适宜")
    if rail > 0: tags.append("护栏承重适配")
    tags = list(dict.fromkeys(tags))[:3]
    total = wind + ori + rail
    score = int(max(0, min(100, round(50 + total * 50 / 24))))
    env = _env_wind_level(answers, params)
    notes: list[str] = []
    if env >= 5: notes.append("高层/强风环境，建议靠内摆放并固定花盆")
    elif env == 4: notes.append("中高楼层风环境，建议避风摆放并加固花盆")
    if _env_value(answers, "railing_safety") == "open": notes.append("开放护栏，建议加装防护网并选用轻量花盆")
    if plant.safety_level == "caution": notes.append("汁液或误食可能有刺激，接触后洗手、避免宠物啃食")
    return tags, "；".join(notes), score


def _recommend_detailed(answers: dict, plants: list[PlantSpecies], params=None, weights=None):
    params = params or _algorithm_parameters(); ranked = []
    for plant in plants:
        detail = _score_plant(answers, plant, params, weights)
        if not detail["excluded"]:
            ranked.append((detail["final_score"], plant, detail["reasons"], detail))
    ranked.sort(key=lambda item: (-item[0], item[1].id))
    return ranked[:int(params["result_count"])]


def _recommend(answers:dict,plants:list[PlantSpecies],params=None,weights=None):
    return [(s, p, r) for s, p, r, _ in _recommend_detailed(answers, plants, params, weights)]


def _card(score: int, plant: PlantSpecies, reasons: list[str], saved: bool = False,
          content: PlantRecommendationCard | None = None, detail: dict | None = None,
          answers: dict | None = None, params: dict | None = None) -> RecommendationCard:
    light = "放在明亮散射光处，避免夏季正午暴晒" if "bright" in plant.light_level else "可适应柔和散射光，避免长期完全阴暗"
    adaptation_tags, safety_note, adaptation_score = [], "", None
    if detail is not None and answers is not None:
        adaptation_tags, safety_note, adaptation_score = _adaptation_fields(detail, answers, plant, params)
    return RecommendationCard(
        plant=plant, score=score, reasons=reasons,
        image_key=content.image_key if content else _IMAGE_MAP.get(plant.id, "plant-default"), saved=saved,
        subtitle=content.subtitle if content else "适合室内陪伴的绿色朋友",
        badge=content.badge if content else ("新手友好" if plant.difficulty == "easy" else "进阶养护"),
        intro=content.intro if content else plant.care_summary,
        theme_code=content.theme_code if content else "forest",
        recommendation_stars=content.recommendation_stars if content else 4,
        adaptation_tags=adaptation_tags, safety_note=safety_note, adaptation_score=adaptation_score,
        care_details={
            "light": content.light_care if content else light,
            "water": content.water_care if content else f"盆土表层干燥后浇透，通常每 {plant.water_interval_min_days}–{plant.water_interval_max_days} 天检查一次",
            "temperature": content.temperature_care if content else f"适宜温度 {plant.temperature_min}–{plant.temperature_max}℃，远离空调直吹和骤冷骤热",
            "fertilizer": content.fertilizer_care if content else "春夏生长期每 3–4 周施一次稀薄通用肥，秋冬减少或暂停",
            "pruning": content.pruning_care if content else "及时剪除黄叶、枯叶和病弱枝，工具使用前后保持清洁",
            "tip": content.tip if content else "浇水前先摸土，不按固定日期盲目浇水；托盘积水要及时倒掉",
        })


def _contents(db: Session, plant_ids: list[int]) -> dict[int, PlantRecommendationCard]:
    if not plant_ids:
        return {}
    rows = db.scalars(select(PlantRecommendationCard).where(PlantRecommendationCard.species_id.in_(plant_ids))).all()
    return {row.species_id: row for row in rows}


def _coerce_garden_area(value) -> int | None:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def _upsert_environment_profile(db: Session, user_id: int, answers: dict) -> None:
    profile = db.scalar(select(EnvironmentProfile).where(EnvironmentProfile.user_id == user_id))
    values: dict = {}
    for key in _ENV_FIELDS:
        if key == "garden_area_sqm":
            continue  # 可选数字输入，单独处理
        if key in _ENV_FIELD_ENUMS:
            raw = answers.get(key)
            values[key] = raw if raw in _ENV_FIELD_ENUMS[key] else None
        elif key in answers:
            values[key] = answers[key]
    # garden_area_sqm：以字符串提交，写库前转 int；非法/空置 None 且不阻断提交；未提交则不改动既有值
    if "garden_area_sqm" in answers:
        raw = answers.get("garden_area_sqm")
        values["garden_area_sqm"] = _coerce_garden_area(raw) if raw not in (None, "") else None
    if profile:
        for k, v in values.items(): setattr(profile, k, v)
        profile.updated_at = datetime.now()  # 显式刷新，确保 B3 环境失效判定可用
    else:
        db.add(EnvironmentProfile(user_id=user_id, **values))
    db.commit()


def _apply_questionnaire(db: Session, user_id: int, answers: dict, with_detail: bool = False):
    ranked = _recommend_with_custom_questions(db, answers, list(db.scalars(select(PlantSpecies).where(PlantSpecies.status == "published")).all()), with_detail=with_detail)
    if not ranked:
        raise HTTPException(422, "当前条件下没有可推荐的植物，请调整答案")
    top = ranked[:int(_algorithm_parameters(db)["result_count"])]
    profile = db.scalar(select(RecommendationProfile).where(RecommendationProfile.user_id == user_id))
    if profile:
        profile.answers = answers; profile.result_species_ids = [t[1].id for t in top]
    else:
        db.add(RecommendationProfile(user_id=user_id, answers=answers, result_species_ids=[t[1].id for t in top]))
    _upsert_environment_profile(db, user_id, answers)
    db.commit()
    return top

def _recommend_with_custom_questions(db:Session,answers:dict,plants:list[PlantSpecies],with_detail:bool=False):
    weights={q.code:float(q.weight) for q in db.scalars(select(QuestionnaireQuestion).where(QuestionnaireQuestion.enabled==True)).all()}
    ranked=_recommend_detailed(answers,plants,_algorithm_parameters(db),weights)
    if with_detail:return ranked
    return [(s,p,r) for s,p,r,_ in ranked]


@router.get("/me/recommendations/status", response_model=RecommendationStatusOut)
def recommendation_status(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return RecommendationStatusOut(
        completed=db.scalar(select(RecommendationProfile.id).where(RecommendationProfile.user_id == user.id)) is not None,
        saved_count=len(db.scalars(select(SavedRecommendation.id).where(SavedRecommendation.user_id == user.id)).all()))


@router.post("/me/recommendations", response_model=list[RecommendationCard])
def create_recommendations(data: QuestionnaireIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    answers=data.answers or {k:v for k,v in data.model_dump(exclude={"answers"}).items() if v is not None}
    _ensure_questions(db)
    required={q.code for q in db.scalars(select(QuestionnaireQuestion).where(QuestionnaireQuestion.enabled==True)).all()}-_ENV_QUESTION_CODES
    if not required.issubset(answers):raise HTTPException(400,"请完成全部测评题目")
    if answers.get("has_pet") in ("yes","no"):answers["has_pet"]=answers["has_pet"]=="yes"
    defaults={"room":"living","light":"medium","direct_sun":"short","ventilation":"normal","experience":"some","care_time":"medium","watering":"regular","has_pet":False,"temperature":"normal","preference":"any",**_ENV_ANSWER_DEFAULTS}
    merged={**defaults,**answers}
    top = _apply_questionnaire(db, user.id, merged, with_detail=True)
    contents = _contents(db, [plant.id for _, plant, *_ in top])
    params = _algorithm_parameters(db)
    return [_card(score, plant, reasons, False, contents.get(plant.id), detail, merged, params) for score, plant, reasons, detail in top]


@router.get("/me/recommendations", response_model=list[RecommendationCard])
def get_recommendations(user: User = Depends(current_user), db: Session = Depends(get_db)):
    profile = db.scalar(select(RecommendationProfile).where(RecommendationProfile.user_id == user.id))
    if not profile:
        return []
    plants_data = list(db.scalars(select(PlantSpecies).where(PlantSpecies.id.in_(profile.result_species_ids))).all())
    by_id = {p.id: p for p in plants_data}
    saved = set(db.scalars(select(SavedRecommendation.species_id).where(SavedRecommendation.user_id == user.id)).all())
    ranked = _recommend_with_custom_questions(db, profile.answers, [by_id[i] for i in profile.result_species_ids if i in by_id], with_detail=True)
    contents = _contents(db, [plant.id for _, plant, *_ in ranked])
    params = _algorithm_parameters(db)
    return [_card(score, plant, reasons, plant.id in saved, contents.get(plant.id), detail, profile.answers, params) for score, plant, reasons, detail in ranked]


@router.post("/me/recommendations/{species_id}/save", response_model=RecommendationCard)
def save_recommendation(species_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    plant = db.get(PlantSpecies, species_id)
    if not plant or plant.status != "published": raise HTTPException(404, "植物不存在")
    exists = db.scalar(select(SavedRecommendation).where(SavedRecommendation.user_id == user.id, SavedRecommendation.species_id == species_id))
    if not exists:
        db.add(SavedRecommendation(user_id=user.id, species_id=species_id)); db.commit()
    content = db.get(PlantRecommendationCard, species_id)
    return _card(95, plant, ["已加入首页，为你持续展示养护建议"], True, content)


@router.delete("/me/recommendations/{species_id}/save", status_code=204)
def remove_saved_recommendation(species_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    item = db.scalar(select(SavedRecommendation).where(
        SavedRecommendation.user_id == user.id,
        SavedRecommendation.species_id == species_id))
    if item:
        db.delete(item); db.commit()
    return Response(status_code=204)


@router.get("/me/recommendations/saved", response_model=list[RecommendationCard])
def saved_recommendations(user: User = Depends(current_user), db: Session = Depends(get_db)):
    items = list(db.scalars(select(SavedRecommendation).where(SavedRecommendation.user_id == user.id)).all())
    if not items:
        return []
    profile = db.scalar(select(RecommendationProfile).where(RecommendationProfile.user_id == user.id))
    score_map: dict[int, int] = {}
    detail_map: dict[int, dict] = {}
    if profile:
        for score, plant, _, detail in _recommend_with_custom_questions(db, profile.answers, [item.species for item in items], with_detail=True):
            score_map[plant.id] = score; detail_map[plant.id] = detail
    items.sort(key=lambda item: (-item.created_at.timestamp(), -score_map.get(item.species_id, 60)))
    contents = _contents(db, [item.species_id for item in items])
    answers = profile.answers if profile else None
    params = _algorithm_parameters(db)
    return [
        _card(score_map.get(item.species_id, 95), item.species, ["根据你的测评选择并收藏"], True, contents.get(item.species_id), detail_map.get(item.species_id), answers, params)
        for item in items
    ]


@router.get("/me/environment", response_model=EnvironmentProfileOut)
def get_environment(user: User = Depends(current_user), db: Session = Depends(get_db)):
    profile = db.scalar(select(EnvironmentProfile).where(EnvironmentProfile.user_id == user.id))
    if not profile: raise HTTPException(404, "还没有养护环境画像，请先完成植物适配测评")
    return profile


@router.put("/me/environment", response_model=EnvironmentProfileOut)
def update_environment(data: QuestionnaireIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    answers=data.answers or {k:v for k,v in data.model_dump(exclude={"answers"}).items() if v is not None}
    if answers.get("has_pet") in ("yes","no"):answers["has_pet"]=answers["has_pet"]=="yes"
    defaults={"room":"living","light":"medium","direct_sun":"short","ventilation":"normal","experience":"some","care_time":"medium","watering":"regular","has_pet":False,"temperature":"normal","preference":"any",**_ENV_ANSWER_DEFAULTS}
    _apply_questionnaire(db, user.id, {**defaults,**answers})
    return db.scalar(select(EnvironmentProfile).where(EnvironmentProfile.user_id == user.id))


@router.post("/me/garden-plans/generate", response_model=GardenPlanGenerateOut)
def generate_garden_plans(data: GardenPlanGenerateIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return garden_planner.generate(db, user.id, data.budget, data.level)


@router.get("/me/garden-plans", response_model=list[GardenPlanSummaryOut])
def list_garden_plans(limit: int = Query(30, ge=1, le=100), user: User = Depends(current_user), db: Session = Depends(get_db)):
    return garden_planner.list_summaries(db, user.id, limit)


@router.get("/me/garden-plans/{scheme_id}", response_model=GardenPlanOut)
def get_garden_plan(scheme_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    plan = garden_planner.get_scheme(db, user.id, scheme_id)
    if not plan:
        raise HTTPException(404, "方案不存在")
    return plan


def _scheme_apply_summary(db: Session, user_id: int, scheme: GardenPlanScheme) -> dict:
    """方案应用状态汇总：按 species_id 合并 items count，统计已落档/缺失/任务数。"""
    items = list(db.scalars(select(GardenPlanItem).where(GardenPlanItem.scheme_id == scheme.id)).all())
    merged: dict[int, int] = {}
    for it in items:
        merged[it.species_id] = merged.get(it.species_id, 0) + it.count
    total_count = sum(merged.values())
    planted_rows = list(db.scalars(select(UserPlant).where(
        UserPlant.user_id == user_id, UserPlant.source_scheme_id == scheme.id, UserPlant.archived == False)).all())
    planted_count = len(planted_rows)
    task_count = db.scalar(select(func.count()).select_from(CareTask).join(UserPlant, CareTask.user_plant_id == UserPlant.id).where(
        UserPlant.user_id == user_id, UserPlant.source_scheme_id == scheme.id, UserPlant.archived == False,
        CareTask.status != "cancelled")) or 0
    return {"scheme": scheme, "merged": merged, "total_count": total_count,
            "planted_rows": planted_rows, "planted_count": planted_count, "task_count": task_count}


@router.post("/me/garden-plans/{scheme_id}/apply", response_model=GardenPlanApplyOut)
def apply_garden_plan(scheme_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    scheme = db.scalar(select(GardenPlanScheme).where(GardenPlanScheme.id == scheme_id, GardenPlanScheme.user_id == user.id))
    if not scheme:
        raise HTTPException(404, "方案不存在")
    summary = _scheme_apply_summary(db, user.id, scheme)
    merged = summary["merged"]
    total_count = summary["total_count"]
    planted_rows = summary["planted_rows"]

    # 每个物种已有（未归档）数量
    existing_by_species: dict[int, int] = {}
    for row in planted_rows:
        existing_by_species[row.species_id] = existing_by_species.get(row.species_id, 0) + 1

    # 该用户全部档案昵称（含归档），用于避重
    all_nicknames = {u.nickname for u in db.scalars(select(UserPlant).where(UserPlant.user_id == user.id)).all()}
    # 方案内已用序号（按物种），用于续号
    seq_by_species: dict[int, int] = {}
    for row in planted_rows:
        seq_by_species[row.species_id] = seq_by_species.get(row.species_id, 0) + 1

    added_ids: list[int] = []
    task_count = 0
    existing_count = len(planted_rows)

    for species_id, need_total in merged.items():
        sp = db.get(PlantSpecies, species_id)
        if not sp:
            continue
        existing = existing_by_species.get(species_id, 0)
        need = need_total - existing
        if need <= 0:
            continue
        # 找该物种的 zone（取第一个 item 的 zone）
        zone = next((it.zone for it in db.scalars(select(GardenPlanItem).where(GardenPlanItem.scheme_id == scheme.id, GardenPlanItem.species_id == species_id)).all() if it.zone), None) or "花园"
        seq = seq_by_species.get(species_id, 0)
        for _ in range(need):
            seq += 1
            # 生成唯一昵称，避开全部已有昵称
            nickname = f"{scheme.name}·{sp.common_name}{seq}号"
            while nickname in all_nicknames:
                seq += 1
                nickname = f"{scheme.name}·{sp.common_name}{seq}号"
            all_nicknames.add(nickname)
            item = _create_user_plant_record(db, user.id, species_id, nickname, zone,
                                              acquired_on=None, source_scheme_id=scheme.id)
            added_ids.append(item.id)
        seq_by_species[species_id] = seq

    # 统计本次新增任务数（新增档案的未取消任务）
    if added_ids:
        task_count = db.scalar(select(func.count()).select_from(CareTask).where(CareTask.user_plant_id.in_(added_ids), CareTask.status != "cancelled")) or 0

    if scheme.applied_at is None:
        scheme.applied_at = datetime.now()
    db.commit()

    planted_count = existing_count + len(added_ids)
    return GardenPlanApplyOut(
        scheme_id=scheme.id,
        applied=(planted_count >= total_count and total_count > 0),
        applied_at=scheme.applied_at,
        total_count=total_count,
        existing_count=existing_count,
        added_count=len(added_ids),
        planted_count=planted_count,
        task_count=task_count,
        plant_ids=added_ids,
    )


@router.get("/me/garden-plans/{scheme_id}/apply-status", response_model=GardenPlanApplyStatusOut)
def garden_plan_apply_status(scheme_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    scheme = db.scalar(select(GardenPlanScheme).where(GardenPlanScheme.id == scheme_id, GardenPlanScheme.user_id == user.id))
    if not scheme:
        raise HTTPException(404, "方案不存在")
    summary = _scheme_apply_summary(db, user.id, scheme)
    total = summary["total_count"]
    planted = summary["planted_count"]
    return GardenPlanApplyStatusOut(
        scheme_id=scheme.id,
        applied=(planted >= total and total > 0),
        applied_at=scheme.applied_at,
        total_count=total,
        planted_count=planted,
        missing_count=max(0, total - planted),
        task_count=summary["task_count"],
    )


class _FAQEntry:
    """养护常见问答条目：标题、命中关键词、标准答案、固定相关度分。"""
    __slots__ = ("title", "keywords", "answer", "score")

    def __init__(self, title: str, keywords: tuple[str, ...], answer: str, score: int):
        self.title = title
        self.keywords = keywords
        self.answer = answer
        self.score = score


_CARE_FAQ: list[_FAQEntry] = [
    _FAQEntry("黄叶原因", ("黄叶", "叶子黄", "发黄"), "叶片发黄常见原因：浇水过多导致烂根、光照不足、缺肥或正常老叶代谢。建议先检查盆土是否长期潮湿，调整浇水频率，并挪到光照更好的位置观察 1-2 周。", 92),
    _FAQEntry("烂根处理", ("烂根", "根腐"), "烂根多是长期积水导致。建议脱盆检查根系，剪除发黑发软的根，用干燥疏松的新土重新上盆，浇水前先摸土确认干燥。", 90),
    _FAQEntry("病虫害防治", ("虫", "蚧壳虫", "蚜虫", "红蜘蛛"), "常见虫害可用稀释后的中性肥皂水或专用杀虫剂喷洒叶片正反面，隔离受感染植株，避免闷养环境滋生虫害。", 88),
    _FAQEntry("浇水频率", ("浇水", "多久浇水", "浇水频率", "怎么浇水"), "没有固定天数适合所有植物，最可靠的方法是手指插入土壤 2-3 厘米检查干湿，表层干透再浇透水，避免按固定日期浇水。", 95),
    _FAQEntry("施肥时机", ("施肥",), "生长旺季（春夏）每 3-4 周施一次稀释的通用液肥，秋冬生长缓慢期减少或停止施肥，刚换盆或植株虚弱时先不施肥。", 87),
    _FAQEntry("换盆时机", ("换盆",), "一般 1-2 年换一次盆，或发现根系从排水孔长出、盆土干得特别快时换盆；新盆比原盆大一号即可，避免过大导致积水。", 86),
]

_FAQ_SNIPPET_LEN = 60


def _faq_snippet(answer: str) -> str:
    text = answer.strip()
    if len(text) <= _FAQ_SNIPPET_LEN:
        return text
    return text[:_FAQ_SNIPPET_LEN] + "…"


def _match_faq(question: str) -> list[tuple[_FAQEntry, int]]:
    """返回按命中关键词数降序的 FAQ 命中列表（不含 0 命中项）。"""
    matches: list[tuple[_FAQEntry, int]] = []
    for entry in _CARE_FAQ:
        hits = sum(1 for k in entry.keywords if k in question)
        if hits > 0:
            matches.append((entry, hits))
    matches.sort(key=lambda item: item[1], reverse=True)
    return matches


def _faq_sources_for_answer(answer: str) -> list[AISourceOut]:
    """按标准答案反查 FAQ，动态生成 sources（供历史消息使用）。"""
    for entry in _CARE_FAQ:
        if entry.answer == answer:
            return [AISourceOut(title=entry.title, snippet=_faq_snippet(entry.answer), score=entry.score)]
    return []


def _message_sources(message) -> list[dict]:
    """从消息生成来源列表（持久化优先，其次 FAQ 反查）；不修改数据库。"""
    if message.role != "assistant":
        return []
    if message.sources_json:
        out: list[dict] = []
        for item in message.sources_json:
            if not isinstance(item, dict):
                continue
            title = item.get("title")
            snippet = item.get("snippet")
            if not isinstance(title, str) or not isinstance(snippet, str):
                continue
            try:
                score = int(item.get("score"))
            except (TypeError, ValueError):
                continue
            score = max(0, min(100, score))
            out.append({
                "title": title,
                "snippet": snippet,
                "score": score,
                "chunk_type": item.get("chunk_type"),
                "source_label": item.get("source_label"),
            })
        if out:
            return out
    if message.source == "faq":
        faq_sources = _faq_sources_for_answer(message.content)
        if faq_sources:
            return [{
                "title": s.title, "snippet": s.snippet, "score": s.score,
                "chunk_type": "faq", "source_label": "常见养护问答库",
            } for s in faq_sources]
    return []


def _rag_plant_context(db: Session, user_id: int) -> dict:
    """只读当前用户未归档植物的物种信息，供 RAG 检索加权；异常返回空结构不阻断。"""
    try:
        plants = list(db.scalars(select(UserPlant).where(UserPlant.user_id == user_id, UserPlant.archived == False).limit(20)).all())
        species_ids = [p.species_id for p in plants if p.species_id]
        names: list[str] = []
        if species_ids:
            names = [s.common_name for s in db.scalars(select(PlantSpecies).where(PlantSpecies.id.in_(species_ids))).all()]
        return {"species_ids": species_ids, "species_names": names}
    except Exception:
        return {"species_ids": [], "species_names": []}


def _ai_plant_context(db: Session, user_id: int) -> str:
    """只提供当前用户自己的最小必要养护资料，不向模型发送账户或鉴权信息。"""
    plants = list(db.scalars(select(UserPlant).where(UserPlant.user_id == user_id, UserPlant.archived == False)).all())
    if not plants:
        return "用户尚未添加植物。"
    species_map = {p.id: p for p in db.scalars(select(PlantSpecies).where(
        PlantSpecies.id.in_([plant.species_id for plant in plants if plant.species_id])
    )).all()}
    lines = []
    for plant in plants[:12]:
        species = species_map.get(plant.species_id)
        if species:
            lines.append(f"- {plant.nickname}（{species.common_name}）：摆放在{plant.location_name}；"
                         f"光照等级={species.light_level}；建议{species.water_interval_min_days}–{species.water_interval_max_days}天检查盆土。")
        else:
            lines.append(f"- {plant.nickname}（未识别品种）：摆放在{plant.location_name}。")
    return "\n".join(lines)


def build_agent_context(db: Session, user: User, hits: list[dict] | None = None) -> str:
    """融合住宅环境、生长阶段、近30天养护表现、今日天气与参考知识，供大模型针对性回答。"""
    base = _ai_plant_context(db, user.id)
    sections: list[str] = []
    settings = get_settings()

    # 住宅环境
    try:
        profile = db.scalar(select(EnvironmentProfile).where(EnvironmentProfile.user_id == user.id))
        if not profile:
            sections.append("【住宅环境】未填写住宅环境档案。")
        else:
            def env_label(code: str, value: str | None) -> str:
                if not value:
                    return "未填写"
                for c, _icon, _t, _d, options in _ENVIRONMENT_QUESTIONS:
                    if c == code:
                        for ov, label in options:
                            if ov == value:
                                return label
                return "未填写"
            garden = f"{profile.garden_area_sqm}㎡" if profile.garden_area_sqm is not None else "未填写"
            sections.append(
                f"【住宅环境】{env_label('floor_level', profile.floor_level)}；朝向：{env_label('orientation', profile.orientation)}；"
                f"风况：{env_label('wind_exposure', profile.wind_exposure)}；护栏：{env_label('railing_safety', profile.railing_safety)}；"
                f"花园面积：{garden}"
            )
    except Exception:
        pass

    # 生长阶段
    try:
        plants = list(db.scalars(select(UserPlant).where(UserPlant.user_id == user.id, UserPlant.archived == False).order_by(UserPlant.id).limit(12)).all())
        if not plants:
            sections.append("【生长阶段】暂无已添加的植物。")
        else:
            species_map = {p.species_id: db.get(PlantSpecies, p.species_id) for p in plants if p.species_id}
            lines = []
            now = datetime.now()
            for plant in plants:
                species = species_map.get(plant.species_id)
                name = species.common_name if species else "未识别品种"
                try:
                    st = growth_stage.compute_stage(plant, species, now)
                    label = st.get("label", "")
                    tip = st.get("tip", "")
                    lines.append(f"- {plant.nickname}（{name}）：{label} — {tip}")
                except Exception:
                    lines.append(f"- {plant.nickname}（{name}）：养护阶段信息暂缺")
            sections.append("【生长阶段】\n" + "\n".join(lines))
    except Exception:
        pass

    # 近30天养护表现
    try:
        stats = care_stats(user=user, db=db)
        sections.append(
            f"【近30天养护表现】近 30 天完成率 {stats.completion_rate}%（完成 {stats.completed_count}/{stats.due_count} 次），"
            f"当前逾期 {stats.open_overdue_count} 条，连续打卡 {stats.streak_days} 天"
        )
    except Exception:
        pass

    # 今日天气
    try:
        setting = db.scalar(select(NotificationSetting).where(NotificationSetting.user_id == user.id))
        city = (setting.city.strip() if setting and setting.city else "") or settings.weather_city or "南宁"
        today, tomorrow, is_demo = _weather_days(city, settings.weather_key)
        if is_demo:
            sections.append(f"【今日天气】{city}：实时天气暂不可用，请勿编造具体天气数值，可提示用户结合实际天气判断")
        else:
            text = (
                f"【今日天气】{city}：今天 {today.text} {today.temp_min}~{today.temp_max}℃、风 {today.wind_level} 级、降雨 {today.rain_mm:g}mm；"
                f"明天 {tomorrow.text} {tomorrow.temp_min}~{tomorrow.temp_max}℃、风 {tomorrow.wind_level} 级、降雨 {tomorrow.rain_mm:g}mm"
            )
            risks = _weather_risks(today, tomorrow)
            if risks:
                text += "；天气风险：" + "、".join(f"{r.title}（{r.action}）" for r in risks)
            else:
                text += "；天气风险：无"
            sections.append(text)
    except Exception:
        pass

    prompt_tip = "（回答若涉及住宅环境、生长阶段、近期养护表现、天气或参考知识，请结合以上信息并自然说明依据，例如“结合你家朝南阳台与今天低温天气……”；未提供的档案与天气不要编造。）"
    result = base + "\n\n" + "\n\n".join(sections) + "\n\n" + prompt_tip
    if hits:
        try:
            from backend.app.services.knowledge_rag import format_reference_block
            result += "\n\n" + format_reference_block(hits)
        except Exception:
            pass
    return result


def _ask_qwen(question: str, context: str, history: list[AIConversationMessage] | None = None) -> str:
    settings = get_settings()
    if not settings.dashscope_api_key:
        raise HTTPException(503, "千问尚未配置：请在后端 .env 填写 DASHSCOPE_API_KEY")
    system = """你是 PlantMate 植物养护助手。使用简洁、友好的中文回答。
只能依据用户提供的植物档案和普适、安全的园艺知识给出建议；不确定时明确说明。
不要编造植物已执行的操作；不要将建议表述为诊断或农药/肥料的精确剂量。"""
    try:
        response = httpx.post(
            f"{settings.dashscope_base_url.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {settings.dashscope_api_key}", "Content-Type": "application/json"},
            json={"model": settings.dashscope_model, "messages": [
                {"role": "system", "content": system + f"\n\n我的植物档案：\n{context}"},
                *[{"role": item.role, "content": item.content} for item in (history or [])[-10:]],
                {"role": "user", "content": question},
            ], "temperature": 0.5, "max_tokens": 600},
            timeout=20.0,
        )
        response.raise_for_status()
        answer = response.json()["choices"][0]["message"]["content"].strip()
        if not answer: raise ValueError("模型未返回文本")
        return answer
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as error:
        raise HTTPException(502, f"千问服务暂时不可用：{str(error)[:100]}")


@router.post("/me/ai/ask", response_model=AskAIOut)
def ask_ai_assistant(data: AskAIIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    question = data.question.strip()
    conversation = None
    if data.conversation_id:
        conversation = db.scalar(select(AIConversation).where(AIConversation.id == data.conversation_id, AIConversation.user_id == user.id))
        if not conversation: raise HTTPException(404, "会话不存在")
    if not conversation:
        conversation = AIConversation(user_id=user.id, title=question[:40])
        db.add(conversation); db.flush()
    history = list(db.scalars(select(AIConversationMessage).where(
        AIConversationMessage.conversation_id == conversation.id
    ).order_by(AIConversationMessage.created_at.desc(), AIConversationMessage.id.desc()).limit(10)).all())
    history.reverse()
    faq_matches = _match_faq(question)
    if faq_matches:
        answer = faq_matches[0][0].answer
        source = "faq"
        sources = [AISourceOut(title=e.title, snippet=_faq_snippet(e.answer), score=e.score) for e, _h in faq_matches[:3]]
        retrieval_count = 0
        persisted_sources = None
    else:
        try:
            from backend.app.services.knowledge_rag import retrieve
            try:
                hits = retrieve(question, _rag_plant_context(db, user.id), top_n=4, db=db)
            except Exception:
                hits = []
            if hits:
                sources = [AISourceOut(title=h["title"], snippet=h["snippet"], score=h["score"]) for h in hits]
                persisted_sources = [{"title": h["title"], "snippet": h["snippet"], "score": int(h["score"]), "chunk_type": h["chunk_type"], "source_label": h["source_label"]} for h in hits]
            else:
                sources = []
                persisted_sources = None
            context = build_agent_context(db, user, hits)
            answer = _ask_qwen(question, context, history)
            source = "qwen"
            retrieval_count = len(sources)
        except HTTPException as error:
            raise error
    db.add_all([
        AIConversationMessage(conversation_id=conversation.id, role="user", content=question),
        AIConversationMessage(conversation_id=conversation.id, role="assistant", content=answer, source=source, sources_json=persisted_sources),
    ])
    conversation.updated_at = datetime.now()
    db.commit()
    return AskAIOut(answer=answer, source=source, conversation_id=conversation.id, sources=sources, retrieval_count=retrieval_count)


@router.post("/me/ai/images", response_model=RecognitionImageOut)
async def upload_ai_image(file: UploadFile = File(...), user: User = Depends(current_user), db: Session = Depends(get_db)):
    if file.content_type not in ("image/jpeg", "image/png", "image/jpg"):
        raise HTTPException(400, "只支持 JPG/PNG 图片")
    content = await file.read()
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(400, "图片不能超过 5MB")
    ext = "png" if file.content_type == "image/png" else "jpg"
    filename = f"diag_{user.id}_{int(datetime.now().timestamp() * 1000)}.{ext}"
    upload_dir = Path(get_settings().upload_dir) / "diagnosis"
    upload_dir.mkdir(parents=True, exist_ok=True)
    (upload_dir / filename).write_bytes(content)
    job = RecognitionJob(user_id=user.id, image_path=f"/uploads/diagnosis/{filename}", status="pending")
    db.add(job); db.commit(); db.refresh(job)
    return RecognitionImageOut(job_id=job.id, image_url=job.image_path, status=job.status)


@router.get("/me/ai/recognition/{job_id}", response_model=RecognitionJobOut)
def get_recognition_job(job_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    job = db.scalar(select(RecognitionJob).where(RecognitionJob.id == job_id, RecognitionJob.user_id == user.id))
    if not job:
        raise HTTPException(404, "识别任务不存在")
    diagnosis_id = db.scalar(select(DiagnosisJob.id).where(DiagnosisJob.recognition_job_id == job.id, DiagnosisJob.user_id == user.id).order_by(DiagnosisJob.id.desc()).limit(1))
    return RecognitionJobOut(job_id=job.id, status=job.status, image_url=job.image_path, diagnosis_id=diagnosis_id, created_at=job.created_at)


def _diagnosis_out(row: DiagnosisJob) -> DiagnosisOut:
    result = row.result or {}
    candidates = [
        DiagnosisCandidateOut(**c)
        for c in (result.get("candidates") or [])
        if isinstance(c, dict) and isinstance(c.get("name"), str) and isinstance(c.get("reason"), str)
    ]
    need_review = bool(result.get("need_review", False))
    return DiagnosisOut(
        diagnosis_id=row.id, recognition_job_id=row.recognition_job_id, status=row.status, message="",
        symptoms=list(row.symptoms or []), candidates=candidates,
        care_advice=result.get("care_advice", ""),
        confidence=float(row.confidence) if row.confidence is not None else None,
        severity=row.severity, need_review=need_review, review_status=row.review_status, created_at=row.created_at,
    )


def _diagnosis_context(db: Session, user: User, plant: UserPlant | None, note: str | None) -> str:
    base = _ai_plant_context(db, user.id)
    lines: list[str] = []
    if plant is not None:
        species = db.get(PlantSpecies, plant.species_id) if plant.species_id else None
        species_name = species.common_name if species else "未识别品种"
        stage = _stage_label(plant.growth_stage) or plant.growth_stage
        lines.append(f"本次咨询植物：{plant.nickname}（{species_name}），摆放在 {plant.location_name}，生长阶段：{stage}。")
    if note:
        lines.append(f"用户补充描述：{note}")
    return "\n".join(lines + [base]) if lines else base


@router.post("/me/ai/diagnosis", response_model=DiagnosisOut)
def create_diagnosis(data: DiagnosisIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    job = db.scalar(select(RecognitionJob).where(RecognitionJob.id == data.recognition_job_id, RecognitionJob.user_id == user.id))
    if not job:
        raise HTTPException(404, "识别任务不存在")
    plant = None
    if data.user_plant_id is not None:
        plant = db.scalar(select(UserPlant).where(UserPlant.id == data.user_plant_id, UserPlant.user_id == user.id))
        if not plant:
            raise HTTPException(404, "植物不存在")
    existing = db.scalar(select(DiagnosisJob).where(
        DiagnosisJob.user_id == user.id, DiagnosisJob.recognition_job_id == job.id, DiagnosisJob.status == "succeeded"
    ).order_by(DiagnosisJob.id.desc()).limit(1))
    if existing:
        return _diagnosis_out(existing)
    filename = Path(job.image_path).name
    abs_path = Path(get_settings().upload_dir) / "diagnosis" / filename
    if not abs_path.exists():
        raise HTTPException(404, "诊断图片不存在")
    result = vision_diagnosis.diagnose_image(str(abs_path), _diagnosis_context(db, user, plant, data.note), data.note)
    if result["status"] != "succeeded":
        job.status = "failed"
        job.error_code = "vision_unavailable"
        db.commit()
        return DiagnosisOut(diagnosis_id=None, recognition_job_id=job.id, status="unavailable",
                            message=result.get("message") or "照片诊断服务暂时不可用，请稍后重试或补充描述症状。")
    candidates = result["candidates"]
    top_confidence = round(max(c["confidence"] for c in candidates), 4) if candidates else None
    severity_order = {"high": 3, "medium": 2, "low": 1}
    severity = max((c["severity"] for c in candidates), key=lambda s: severity_order.get(s, 0), default=None)
    need_review = bool(result.get("need_review")) or (
        bool(candidates) and ((top_confidence is not None and top_confidence < 0.6) or any(c["severity"] == "high" for c in candidates))
    )
    review_status = "pending" if need_review else "not_required"
    # selected_species_id：按置信度从高到低第一个与 published 物种名精确相等的候选
    selected_species_id = None
    if candidates:
        published_names = {s.common_name: s.id for s in db.scalars(select(PlantSpecies).where(PlantSpecies.status == "published")).all()}
        for c in candidates:
            if c["name"] in published_names:
                selected_species_id = published_names[c["name"]]
                break
    row = DiagnosisJob(
        user_id=user.id, user_plant_id=plant.id if plant else None, recognition_job_id=job.id,
        status="succeeded", symptoms=result.get("symptoms") or [],
        result={"candidates": candidates, "care_advice": result.get("care_advice", ""), "need_review": need_review},
        confidence=top_confidence, severity=severity, review_status=review_status,
    )
    job.status = "succeeded"
    job.candidates = [{"name": c["name"], "confidence": c["confidence"], "severity": c["severity"]} for c in candidates]
    job.confidence = top_confidence
    job.error_code = None
    job.selected_species_id = selected_species_id
    db.add(row); db.commit(); db.refresh(row)
    return _diagnosis_out(row)


@router.get("/me/ai/diagnosis/{diagnosis_id}", response_model=DiagnosisOut)
def get_diagnosis(diagnosis_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    row = db.scalar(select(DiagnosisJob).where(DiagnosisJob.id == diagnosis_id, DiagnosisJob.user_id == user.id))
    if not row:
        raise HTTPException(404, "诊断记录不存在")
    return _diagnosis_out(row)


@router.post("/me/ai/diagnosis/{diagnosis_id}/followup", response_model=DiagnosisFollowupOut)
def create_diagnosis_followup(diagnosis_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    row = db.scalar(select(DiagnosisJob).where(DiagnosisJob.id == diagnosis_id, DiagnosisJob.user_id == user.id))
    if not row:
        raise HTTPException(404, "诊断记录不存在")
    if row.status != "succeeded":
        raise HTTPException(400, "该诊断暂无有效结果，无法生成复查任务")
    # 幂等：已有未取消的复查任务
    if row.followup_task_id:
        task = db.get(CareTask, row.followup_task_id)
        if task and task.status != "cancelled":
            return DiagnosisFollowupOut(task_id=task.id, scheduled_at=task.scheduled_at, care_type=task.care_type, created=False)
    # 选定植物
    plant = None
    if row.user_plant_id:
        plant = db.scalar(select(UserPlant).where(UserPlant.id == row.user_plant_id, UserPlant.user_id == user.id, UserPlant.archived == False))
    if not plant:
        plant = db.scalar(select(UserPlant).where(UserPlant.user_id == user.id, UserPlant.archived == False).order_by(UserPlant.id).limit(1))
    if not plant:
        raise HTTPException(400, "请先添加一株植物后再安排复查任务")
    target_date = (datetime.now() + timedelta(days=3)).date()
    scheduled_at = datetime(target_date.year, target_date.month, target_date.day, 9, 0, 0)
    day_start = datetime(target_date.year, target_date.month, target_date.day, 0, 0, 0)
    day_end = day_start + timedelta(days=1)
    existing = db.scalar(select(CareTask).where(
        CareTask.user_plant_id == plant.id, CareTask.care_type == "checkup", CareTask.status != "cancelled",
        CareTask.scheduled_at >= day_start, CareTask.scheduled_at < day_end,
    ).order_by(CareTask.id).limit(1))
    if existing:
        row.followup_task_id = existing.id
        db.commit()
        return DiagnosisFollowupOut(task_id=existing.id, scheduled_at=existing.scheduled_at, care_type="checkup", created=False)
    result = row.result or {}
    cands = result.get("candidates") or []
    name = (cands[0].get("name") if cands and isinstance(cands[0], dict) else "")
    note = f"照片诊断复查：观察「{name}」的恢复情况，对比症状是否缓解" if name else "照片诊断复查：观察叶片状态是否改善，按诊断建议护理"
    note = note[:200]
    task = CareTask(user_plant_id=plant.id, care_type="checkup", scheduled_at=scheduled_at, status="pending",
                    note=note, planned_stage=plant.growth_stage, cycle_factor=None, source="diagnosis_followup")
    db.add(task); db.flush()
    row.followup_task_id = task.id
    db.commit(); db.refresh(task)
    return DiagnosisFollowupOut(task_id=task.id, scheduled_at=task.scheduled_at, care_type="checkup", created=True)


@router.get("/me/ai/conversations", response_model=list[AIConversationOut])
def ai_conversations(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return list(db.scalars(select(AIConversation).where(AIConversation.user_id == user.id).order_by(AIConversation.updated_at.desc())).all())


@router.get("/me/ai/conversations/{conversation_id}/messages", response_model=list[AIConversationMessageOut])
def ai_conversation_messages(conversation_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    conversation = db.scalar(select(AIConversation).where(AIConversation.id == conversation_id, AIConversation.user_id == user.id))
    if not conversation: raise HTTPException(404, "会话不存在")
    rows = list(db.scalars(select(AIConversationMessage).where(AIConversationMessage.conversation_id == conversation_id).order_by(AIConversationMessage.created_at, AIConversationMessage.id)).all())
    result: list[AIConversationMessageOut] = []
    for m in rows:
        sources = [AISourceOut(title=s["title"], snippet=s["snippet"], score=s["score"]) for s in _message_sources(m)]
        result.append(AIConversationMessageOut(
            id=m.id, role=m.role, content=m.content, source=m.source,
            created_at=m.created_at, sources=sources,
        ))
    return result


@router.delete("/me/ai/conversations/{conversation_id}", status_code=204)
def delete_ai_conversation(conversation_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    conversation = db.scalar(select(AIConversation).where(AIConversation.id == conversation_id, AIConversation.user_id == user.id))
    if not conversation: raise HTTPException(404, "会话不存在")
    db.execute(delete(AIConversationMessage).where(AIConversationMessage.conversation_id == conversation_id))
    db.delete(conversation); db.commit()
    return Response(status_code=204)


@router.get("/me/notification-settings", response_model=NotificationSettingOut)
def get_notification_settings(user: User = Depends(current_user), db: Session = Depends(get_db)):
    setting = db.scalar(select(NotificationSetting).where(NotificationSetting.user_id == user.id))
    if not setting:
        setting = NotificationSetting(user_id=user.id)
        db.add(setting); db.commit(); db.refresh(setting)
    return setting


@router.put("/me/notification-settings", response_model=NotificationSettingOut)
def update_notification_settings(data: NotificationSettingIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    setting = db.scalar(select(NotificationSetting).where(NotificationSetting.user_id == user.id))
    if not setting:
        setting = NotificationSetting(user_id=user.id); db.add(setting)
    setting.enabled = data.enabled
    setting.start_time = data.start_time
    setting.end_time = data.end_time
    setting.advance_minutes = data.advance_minutes
    # 仅在请求显式包含 city 时更新；strip 后空字符串存 None，避免旧客户端漏传时清空城市
    fields = data.model_dump(exclude_unset=True)
    if "city" in fields:
        setting.city = (fields["city"] or "").strip() or None
    db.commit(); db.refresh(setting)
    return setting


@router.post("/me/notification-settings/subscribe-ack", response_model=NotificationSettingOut)
def ack_subscribe(data: SubscribeAckIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    setting = db.scalar(select(NotificationSetting).where(NotificationSetting.user_id == user.id))
    if not setting:
        setting = NotificationSetting(user_id=user.id); db.add(setting)
    setting.subscribed = data.granted
    db.commit(); db.refresh(setting)
    return setting


@router.post("/admin/login", response_model=TokenOut)
def admin_login(data: AdminLoginIn, db: Session = Depends(get_db)):
    admin = db.scalar(select(AdminUser).where(AdminUser.username == data.username))
    if not admin or not verify_password(data.password, admin.password_hash): raise HTTPException(401, "用户名或密码错误")
    return TokenOut(access_token=create_token(str(admin.id), "admin"), user_id=admin.id)


@router.get("/admin/dashboard")
def dashboard(_: AdminUser = Depends(current_admin), db: Session = Depends(get_db)):
    return {"users": db.query(User).count(), "plant_species": db.query(PlantSpecies).count(), "user_plants": db.query(UserPlant).count(), "pending_tasks": db.query(CareTask).filter(CareTask.status == "pending").count()}


@router.get("/admin/users")
def admin_users(q: str | None = Query(None), _: AdminUser = Depends(current_admin), db: Session = Depends(get_db)):
    """用户管理只提供业务查看，不暴露 openid 等微信身份数据。"""
    stmt = select(User)
    if q:
        stmt = stmt.where(User.nickname.like(f"%{q.strip()}%"))
    users = list(db.scalars(stmt.order_by(User.id.desc())).all())
    if not users:
        return []
    completed_ids = set(db.scalars(select(RecommendationProfile.user_id).where(
        RecommendationProfile.user_id.in_([item.id for item in users])
    )).all())
    return [{
        "id": item.id,
        "nickname": item.nickname,
        "avatar_url": item.avatar_url,
        "questionnaire_completed": item.id in completed_ids,
    } for item in users]


@router.get("/admin/users/{user_id}")
def admin_user_detail(user_id: int, _: AdminUser = Depends(current_admin), db: Session = Depends(get_db)):
    """返回用户基本资料、测评答案、推荐结果和 AI 会话索引。"""
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(404, "用户不存在")
    profile = db.scalar(select(RecommendationProfile).where(RecommendationProfile.user_id == user_id))
    recommendations = []
    if profile:
        plants = list(db.scalars(select(PlantSpecies).where(
            PlantSpecies.id.in_(profile.result_species_ids or []), PlantSpecies.status == "published"
        )).all()) if profile.result_species_ids else []
        by_id = {plant.id: plant for plant in plants}
        ranked = _recommend_with_custom_questions(db, profile.answers, [by_id[item] for item in profile.result_species_ids if item in by_id])
        recommendations = [{
            "plant_id": plant.id,
            "plant_name": plant.common_name,
            "score": score,
            "reasons": reasons,
        } for score, plant, reasons in ranked]
    conversations = list(db.scalars(select(AIConversation).where(
        AIConversation.user_id == user_id
    ).order_by(AIConversation.updated_at.desc())).all())
    return {
        "id": user.id,
        "nickname": user.nickname,
        "avatar_url": user.avatar_url,
        "questionnaire_completed": profile is not None,
        "answers": profile.answers if profile else None,
        "recommendations": recommendations,
        "ai_conversations": [{
            "id": item.id,
            "title": item.title,
            "messages": [{
                "id": message.id,
                "role": message.role,
                "content": message.content,
                "source": message.source,
            } for message in db.scalars(select(AIConversationMessage).where(
                AIConversationMessage.conversation_id == item.id
            ).order_by(AIConversationMessage.created_at, AIConversationMessage.id)).all()],
        } for item in conversations],
    }

@router.get("/admin/ai/conversations")
def admin_ai_conversations(q:str|None=Query(None),source:str|None=Query(None),page:int=Query(1,ge=1),page_size:int=Query(20,ge=1,le=100),_:AdminUser=Depends(current_admin),db:Session=Depends(get_db)):
    stmt=select(AIConversation,User).join(User,User.id==AIConversation.user_id)
    if q:stmt=stmt.where(User.nickname.like(f"%{q.strip()}%"))
    rows=list(db.execute(stmt.order_by(AIConversation.updated_at.desc(),AIConversation.id.desc())).all())
    items=[]
    for conversation,user in rows:
        messages=list(db.scalars(select(AIConversationMessage).where(AIConversationMessage.conversation_id==conversation.id).order_by(AIConversationMessage.id)).all())
        sources=sorted({m.source for m in messages if m.role=="assistant" and m.source})
        source_type="mixed" if len(sources)>1 else sources[0] if sources else "unknown"
        if source and source!="all" and source_type!=source:continue
        items.append({"id":conversation.id,"user_id":user.id,"nickname":user.nickname,"avatar_url":user.avatar_url,"title":conversation.title,"source":source_type,"message_count":len(messages),"updated_at":conversation.updated_at})
    total=len(items);start=(page-1)*page_size
    return {"items":items[start:start+page_size],"total":total,"page":page,"page_size":page_size}

@router.get("/admin/ai/conversations/{conversation_id}")
def admin_ai_conversation_detail(conversation_id:int,_:AdminUser=Depends(current_admin),db:Session=Depends(get_db)):
    conversation=db.get(AIConversation,conversation_id)
    if not conversation:raise HTTPException(404,"会话不存在")
    user=db.get(User,conversation.user_id)
    messages=list(db.scalars(select(AIConversationMessage).where(AIConversationMessage.conversation_id==conversation_id).order_by(AIConversationMessage.created_at,AIConversationMessage.id)).all())
    return {"id":conversation.id,"title":conversation.title,"user":{"id":user.id,"nickname":user.nickname,"avatar_url":user.avatar_url} if user else None,"messages":[{"id":m.id,"sequence":index+1,"role":m.role,"content":m.content,"source":m.source,"created_at":m.created_at,"sources":_message_sources(m)} for index,m in enumerate(messages)]}

@router.delete("/admin/ai/conversations/{conversation_id}",status_code=204)
def admin_delete_ai_conversation(conversation_id:int,_:AdminUser=Depends(current_admin),db:Session=Depends(get_db)):
    conversation=db.get(AIConversation,conversation_id)
    if not conversation:raise HTTPException(404,"会话不存在")
    db.execute(delete(AIConversationMessage).where(AIConversationMessage.conversation_id==conversation_id));db.delete(conversation);db.commit();return Response(status_code=204)


def _env_summary_text(profile: EnvironmentProfile | None) -> str:
    """住宅环境摘要（与 build_agent_context 同口径，供管理端详情展示）。"""
    if not profile:
        return "未填写住宅环境档案"
    def env_label(code: str, value: str | None) -> str:
        if not value:
            return "未填写"
        for c, _icon, _t, _d, options in _ENVIRONMENT_QUESTIONS:
            if c == code:
                for ov, label in options:
                    if ov == value:
                        return label
        return "未填写"
    garden = f"{profile.garden_area_sqm}㎡" if profile.garden_area_sqm is not None else "未填写"
    return (
        f"{env_label('floor_level', profile.floor_level)}；朝向：{env_label('orientation', profile.orientation)}；"
        f"风况：{env_label('wind_exposure', profile.wind_exposure)}；护栏：{env_label('railing_safety', profile.railing_safety)}；"
        f"花园面积：{garden}"
    )


@router.get("/admin/ai/diagnoses")
def admin_ai_diagnoses(review_status:str="all",severity:str="all",q:str|None=Query(None),page:int=Query(1,ge=1),page_size:int=Query(20,ge=1,le=100),_:AdminUser=Depends(current_admin),db:Session=Depends(get_db)):
    stmt=select(DiagnosisJob,User).join(User,User.id==DiagnosisJob.user_id).outerjoin(UserPlant,UserPlant.id==DiagnosisJob.user_plant_id).outerjoin(PlantSpecies,PlantSpecies.id==UserPlant.species_id)
    if q and q.strip():
        stmt=stmt.where(User.nickname.like(f"%{q.strip()}%"))
    if severity in {"low","medium","high","attention"}:
        stmt=stmt.where(DiagnosisJob.severity==severity)
    if review_status in {"pending","approved","rejected","not_required"}:
        stmt=stmt.where(DiagnosisJob.review_status==review_status)
    total=len(list(db.execute(stmt).all()))
    rows=list(db.execute(stmt.order_by(DiagnosisJob.created_at.desc(),DiagnosisJob.id.desc()).offset((page-1)*page_size).limit(page_size)).all())
    items=[]
    for row,user in rows:
        plant=db.get(UserPlant,row.user_plant_id) if row.user_plant_id else None
        species=db.get(PlantSpecies,plant.species_id) if plant and plant.species_id else None
        result=row.result if isinstance(row.result,dict) else {}
        cands=result.get("candidates") if isinstance(result.get("candidates"),list) else []
        items.append({
            "id":row.id,"user_id":row.user_id,"nickname":user.nickname,"avatar_url":user.avatar_url,
            "user_plant_id":row.user_plant_id,"plant_nickname":plant.nickname if plant else None,
            "species_name":species.common_name if species else None,
            "status":row.status,"severity":row.severity,
            "confidence":float(row.confidence) if row.confidence is not None else None,
            "review_status":row.review_status,"review_note":row.review_note,
            "top_candidate":(cands[0].get("name") if cands and isinstance(cands[0],dict) else ""),
            "candidate_count":len(cands),
            "created_at":row.created_at,"reviewed_at":row.reviewed_at,
        })
    pending_count=len(list(db.scalars(select(DiagnosisJob).where(DiagnosisJob.status=="succeeded",DiagnosisJob.review_status=="pending")).all()))
    return {"items":items,"total":total,"page":page,"page_size":page_size,"pending_count":pending_count}


@router.get("/admin/ai/diagnoses/{diagnosis_id}")
def admin_ai_diagnosis_detail(diagnosis_id:int,_:AdminUser=Depends(current_admin),db:Session=Depends(get_db)):
    row=db.get(DiagnosisJob,diagnosis_id)
    if not row:raise HTTPException(404,"诊断记录不存在")
    user=db.get(User,row.user_id)
    plant=db.get(UserPlant,row.user_plant_id) if row.user_plant_id else None
    species=db.get(PlantSpecies,plant.species_id) if plant and plant.species_id else None
    profile=db.scalar(select(EnvironmentProfile).where(EnvironmentProfile.user_id==row.user_id))
    recog=db.get(RecognitionJob,row.recognition_job_id) if row.recognition_job_id else None
    reviewer=db.get(AdminUser,row.reviewed_by) if row.reviewed_by else None
    result=row.result if isinstance(row.result,dict) else {}
    cands=result.get("candidates") if isinstance(result.get("candidates"),list) else []
    return {
        "id":row.id,"user_id":row.user_id,"nickname":user.nickname if user else "","avatar_url":user.avatar_url if user else None,
        "created_at":row.created_at,"status":row.status,"review_status":row.review_status,"review_note":row.review_note,
        "reviewed_at":row.reviewed_at,"reviewed_by":row.reviewed_by,
        "reviewed_by_name":reviewer.display_name if reviewer else None,
        "severity":row.severity,"confidence":float(row.confidence) if row.confidence is not None else None,
        "symptoms":row.symptoms if isinstance(row.symptoms,list) else [],
        "candidates":cands,"care_advice":result.get("care_advice",""),
        "need_review":bool(result.get("need_review",False)),
        "recognition_job_id":row.recognition_job_id,"followup_task_id":row.followup_task_id,
        "image_url":recog.image_path if recog else None,
        "user_plant":{"id":plant.id,"nickname":plant.nickname,"location_name":plant.location_name,"species_name":species.common_name if species else None,"growth_stage":plant.growth_stage} if plant else None,
        "environment":_env_summary_text(profile),
    }


@router.put("/admin/ai/diagnoses/{diagnosis_id}/review")
def admin_review_diagnosis(diagnosis_id:int,data:DiagnosisReviewIn,admin:AdminUser=Depends(current_admin),db:Session=Depends(get_db)):
    row=db.get(DiagnosisJob,diagnosis_id)
    if not row:raise HTTPException(404,"诊断记录不存在")
    if row.status!="succeeded":raise HTTPException(400,"该诊断未成功完成，无法复核")
    note=(data.review_note or "").strip() or None
    old={"review_status":row.review_status,"review_note":row.review_note}
    row.review_status=data.review_status
    row.review_note=note
    row.reviewed_by=admin.id
    row.reviewed_at=datetime.now()
    new={"review_status":row.review_status,"review_note":row.review_note}
    db.add(AuditLog(admin_user_id=admin.id,action="diagnosis_review",object_type="diagnosis_job",object_id=str(row.id),before_data=old,after_data=new))
    db.commit();db.refresh(row)
    return {"diagnosis_id":row.id,"review_status":row.review_status,"review_note":row.review_note,"reviewed_by":row.reviewed_by,"reviewed_by_name":admin.display_name,"reviewed_at":row.reviewed_at}

@router.get("/admin/questionnaire/questions")
def admin_questions(_: AdminUser=Depends(current_admin),db:Session=Depends(get_db)):
    _ensure_questions(db)
    return [_question_payload(db,q) for q in db.scalars(select(QuestionnaireQuestion).order_by(QuestionnaireQuestion.sort_order)).all()]

@router.get("/admin/recommendation-parameters")
def admin_recommendation_parameters(_:AdminUser=Depends(current_admin),db:Session=Depends(get_db)):
    p=_algorithm_parameters(db)
    plants=list(db.scalars(select(PlantSpecies).where(PlantSpecies.status=="published").order_by(PlantSpecies.id)).all())
    succulent_plants=[{"id":x.id,"name":x.common_name} for x in plants if _has_tag(x,"succulent")]
    flowering_plants=[{"id":x.id,"name":x.common_name} for x in plants if _has_tag(x,"flowering")]
    room_weight=db.scalar(select(QuestionnaireQuestion.weight).where(QuestionnaireQuestion.code=="room",QuestionnaireQuestion.enabled==True))
    base=float(room_weight) if room_weight is not None else _CORE_QUESTION_WEIGHT
    definitions={"light_answer_levels":_LIGHT_ANSWER_LEVEL,"plant_light_ranges":_LIGHT_RANGES,"unknown_light_default_range":[2,3],"temperature_answer_values":_TEMPERATURE_ANSWER_VALUE,"humid_families":sorted(_HUMID_LOVING_FAMILIES),"drought_families":["Cactaceae","Crassulaceae"],"succulent_plants":succulent_plants,"flowering_plants":flowering_plants,"plant_categories":["foliage","flowering","succulent","fern","palm","vine","woody"],"plant_tags":["succulent","flowering","humid_loving","drought_tolerant","fern","vine","woody","palm","toxic"],"score_parameter_range":[-50,50],"result_count_range":[1,10],"boundary_range":[0,100],"weight_baseline":round(base,4),"pet_filter":"用户选择有宠物且植物 pet_safe=false 时直接排除","wind_resistance_levels":{"strong":3,"medium":2,"weak":1}}
    return {"formula":f"最终分数 = 限制在最低～最高分（基础分 + Σ[题目原始匹配分 × 题目权重 ÷ {base:g}]）","parameters":p,"defaults":_DEFAULT_ALGORITHM_PARAMETERS,"definitions":definitions,"sections":[
      {"name":"宠物安全","code":"has_pet","type":"强制过滤","rules":[["有宠物且植物 pet_safe=false",None,"直接排除"],["通过安全过滤",0,"增加宠物友好理由"]]},
      {"name":"自然光照","code":"light","type":"区间匹配","rules":[["位于植物适宜光照范围",20],["与范围相差不超过1级",6],["其他情况",-10]],"mapping":_LIGHT_RANGES},
      {"name":"直射阳光","code":"direct_sun","type":"条件匹配","rules":[["无直射光且植物最低光照要求≥3",-10],["直射4小时以上且植物最高适应值≥3.5",8],["其他情况",0]]},
      {"name":"经验与难度","code":"experience","type":"矩阵匹配","matrix":_EXPERIENCE_DIFFICULTY_SCORE},
      {"name":"养护时间","code":"care_time","type":"条件匹配","rules":[["时间少且最短浇水周期≥8天",10],["时间多且最长浇水周期≤9天",6],["其他情况",0]]},
      {"name":"浇水习惯","code":"watering","type":"条件匹配","rules":[["经常忘记且最短周期≥10天",10],["经常忘记且最长周期≤6天",-12],["经常浇水且为仙人掌/多肉或最短周期≥14天",-12],["经常浇水且最长周期≤9天",8],["定期检查或其他情况",0]]},
      {"name":"通风情况","code":"ventilation","type":"喜湿植物匹配","rules":[["喜湿植物且通风良好",8],["喜湿植物且通风较弱",-8],["其他情况",0]],"families":sorted(_HUMID_LOVING_FAMILIES)},
      {"name":"环境温度","code":"temperature","type":"区间匹配","rules":[["参考温度位于适宜范围",6],["不在适宜范围",-4]],"mapping":_TEMPERATURE_ANSWER_VALUE},
      {"name":"植物偏好","code":"preference","type":"类型匹配","rules":[["多肉偏好匹配",20],["多肉偏好不匹配",-8],["开花偏好匹配",18],["开花偏好不匹配",-6],["观叶偏好匹配",12],["观叶偏好不匹配",-5],["没有偏好",3]],"succulent_plants":succulent_plants,"flowering_plants":flowering_plants},
      {"name":"摆放房间","code":"room","type":"暂不计分","rules":[["仅保存环境画像",0]]},
      {"name":"环境适应性与安全","code":"env","type":"硬过滤与加分","rules":[
        ["受限物种 safety_level=restricted",None,"直接排除"],
        ["住宅风环境等级 > 植物 max_floor_level",None,"直接排除"],
        ["风环境等级≥5 且抗风=weak",None,"直接排除"],
        ["开放护栏且盆栽估重 > 阈值",None,"直接排除"],
        ["抗风适应（风环境等级≥3）",p["wind_match"],"strong 匹配加分 / weak 减分"],
        ["朝向适应（非南向）",p["orientation_match"],"适宜朝向加分 / 不匹配减分"],
        ["护栏承重（封闭护栏+重盆栽）",p["load_match"],"加分"]
      ]}
    ]}

def _validate_algorithm_parameters(data:dict):
    p={**_DEFAULT_ALGORITHM_PARAMETERS,**data}
    for key,value in p.items():
        if key=="experience_matrix":
            for row in value.values():
                if any(not isinstance(v,(int,float)) or v < -50 or v > 50 for v in row.values()):raise HTTPException(400,"经验难度分必须在 -50～50")
        elif key=="result_count":
            if not isinstance(value,(int,float)) or not 1<=int(value)<=10:raise HTTPException(400,"推荐数量必须在 1～10")
        elif key=="open_railing_max_weight_kg":
            if not isinstance(value,(int,float)) or not 0<=value<=50:raise HTTPException(400,"开放护栏承重阈值必须在 0～50 kg")
        elif key in ("base_score","minimum_score","maximum_score"):
            if not isinstance(value,(int,float)) or not 0<=value<=100:raise HTTPException(400,"基础分和分数边界必须在 0～100")
        elif not isinstance(value,(int,float)) or value < -50 or value > 50:raise HTTPException(400,f"参数 {key} 必须在 -50～50")
    if p["minimum_score"]>=p["maximum_score"]:raise HTTPException(400,"最低分必须小于最高分")
    return p

@router.put("/admin/recommendation-parameters")
def admin_save_recommendation_parameters(data:dict,_:AdminUser=Depends(current_admin),db:Session=Depends(get_db)):
    p=_validate_algorithm_parameters(data.get("parameters") or {})
    row=db.get(RecommendationAlgorithmConfig,1)
    if not row:row=RecommendationAlgorithmConfig(id=1,parameters=p);db.add(row)
    else:row.parameters=p
    db.commit();return {"parameters":p}

@router.post("/admin/recommendation-parameters/reset")
def admin_reset_recommendation_parameters(_:AdminUser=Depends(current_admin),db:Session=Depends(get_db)):
    row=db.get(RecommendationAlgorithmConfig,1)
    if not row:row=RecommendationAlgorithmConfig(id=1,parameters=_DEFAULT_ALGORITHM_PARAMETERS.copy());db.add(row)
    else:row.parameters=_DEFAULT_ALGORITHM_PARAMETERS.copy()
    db.commit();return {"parameters":row.parameters}

@router.post("/admin/recommendation-parameters/simulate")
def admin_simulate_recommendation(data:dict,_:AdminUser=Depends(current_admin),db:Session=Depends(get_db)):
    answers=data.get("answers") or {};defaults={"room":"living","light":"medium","direct_sun":"short","ventilation":"normal","experience":"some","care_time":"medium","watering":"regular","has_pet":False,"temperature":"normal","preference":"any"};answers={**defaults,**answers}
    if answers.get("has_pet") in ("yes","no"):answers["has_pet"]=answers["has_pet"]=="yes"
    params=_algorithm_parameters(db);weights={q.code:float(q.weight) for q in db.scalars(select(QuestionnaireQuestion).where(QuestionnaireQuestion.enabled==True)).all()}
    recommended=[];excluded=[]
    for plant in db.scalars(select(PlantSpecies).where(PlantSpecies.status=="published").order_by(PlantSpecies.id)).all():
        detail=_score_plant(answers,plant,params,weights);item={"plant_id":plant.id,"plant_name":plant.common_name,**detail}
        (excluded if detail["excluded"] else recommended).append(item)
    recommended.sort(key=lambda item:(-item["final_score"],item["plant_id"]));return {"recommended":recommended[:int(params["result_count"])],"excluded":excluded}

@router.post("/admin/questionnaire/questions",status_code=201)
def admin_create_question(data:dict,_:AdminUser=Depends(current_admin),db:Session=Depends(get_db)):
    title=str(data.get("title","")).strip(); options=data.get("options") or []
    if not title or len(options)<2: raise HTTPException(400,"题目名称不能为空，且至少需要两个选项")
    questions=list(db.scalars(select(QuestionnaireQuestion).where(QuestionnaireQuestion.enabled==True)).all())
    new_count=len(questions)+1; new_weight=round(1/new_count,4)
    for q in questions:q.weight=new_weight
    code=f"question_{int(_time.time()*1000)}"
    question=QuestionnaireQuestion(code=code,title=title,description=data.get("description"),icon=data.get("icon") or "🌱",weight=round(1-new_weight*len(questions),4),sort_order=len(questions)+1,enabled=True)
    db.add(question);db.flush()
    for i,item in enumerate(options,1):
        label=str(item.get("label","")).strip()
        if not label: raise HTTPException(400,"选项名称不能为空")
        db.add(QuestionnaireOption(question_id=question.id,code=f"option_{i}",label=label,sort_order=i,plant_scores=item.get("plant_scores") or {}))
    db.commit();db.refresh(question);return _question_payload(db,question)

@router.put("/admin/questionnaire/questions/{question_id}")
def admin_update_question(question_id:int,data:dict,_:AdminUser=Depends(current_admin),db:Session=Depends(get_db)):
    question=db.get(QuestionnaireQuestion,question_id)
    if not question:raise HTTPException(404,"题目不存在")
    title=str(data.get("title","")).strip();options=data.get("options") or []
    if not title or len(options)<2:raise HTTPException(400,"题目名称不能为空，且至少需要两个选项")
    question.title=title;question.description=data.get("description");question.icon=data.get("icon") or "🌱";question.sort_order=int(data.get("sort_order",question.sort_order))
    old={o.id:o for o in db.scalars(select(QuestionnaireOption).where(QuestionnaireOption.question_id==question_id)).all()}
    kept=set()
    for i,item in enumerate(options,1):
        option=old.get(item.get("id"))
        if option:kept.add(option.id)
        else:option=QuestionnaireOption(question_id=question_id,code=f"option_{int(_time.time()*1000)}_{i}");db.add(option)
        option.label=str(item.get("label","")).strip();option.sort_order=i;option.plant_scores=item.get("plant_scores") or {}
        if not option.label:raise HTTPException(400,"选项名称不能为空")
    for oid,option in old.items():
        if oid not in kept:db.delete(option)
    db.commit();db.refresh(question);return _question_payload(db,question)

@router.put("/admin/questionnaire/weights")
def admin_update_weights(data:dict,_:AdminUser=Depends(current_admin),db:Session=Depends(get_db)):
    weights=data.get("weights") or []
    total=sum(float(item.get("weight",0)) for item in weights)
    if abs(total-1)>0.0001:raise HTTPException(400,f"所有题目权重之和必须等于 1，当前为 {total:.4f}")
    for item in weights:
        value=float(item["weight"])
        if value<=0 or value>1:raise HTTPException(400,"每道题权重必须大于 0 且不超过 1")
        question=db.get(QuestionnaireQuestion,int(item["id"]))
        if question:question.weight=value;question.sort_order=int(item.get("sort_order",question.sort_order))
    db.commit();return {"total":1}

@router.delete("/admin/questionnaire/questions/{question_id}",status_code=204)
def admin_delete_question(question_id:int,_:AdminUser=Depends(current_admin),db:Session=Depends(get_db)):
    question=db.get(QuestionnaireQuestion,question_id)
    if not question:raise HTTPException(404,"题目不存在")
    db.execute(delete(QuestionnaireOption).where(QuestionnaireOption.question_id==question_id));db.delete(question);db.flush()
    remaining=list(db.scalars(select(QuestionnaireQuestion).where(QuestionnaireQuestion.enabled==True)).all())
    if not remaining:raise HTTPException(400,"至少保留一道题目")
    total=sum(float(q.weight) for q in remaining)
    for q in remaining:q.weight=float(q.weight)/total
    db.commit();return Response(status_code=204)


# 推荐卡字段：与 plant_species 主表字段区分。物种新增字段（wind_resistance 等，见
# migration_innovation_1.sql）不属于卡片字段，会通过 PlantOut/PlantAdminIn 自动透传读写。
_PLANT_CARD_FIELDS = (
    "subtitle", "badge", "intro", "light_care", "water_care", "temperature_care",
    "fertilizer_care", "pruning_care", "tip", "image_key", "theme_code", "recommendation_stars",
)


def _admin_plant_out(species: PlantSpecies, card: PlantRecommendationCard | None) -> PlantAdminOut:
    base = PlantOut.model_validate(species).model_dump()
    base.pop("light_care", None)
    card_values = {field: getattr(card, field) for field in _PLANT_CARD_FIELDS} if card else {}
    return PlantAdminOut(**base, status=species.status, **card_values)


# 精准选配新增字段的默认值与范围校验（A2 8 个 + A3 plant_tags/plant_category）
_PLANT_INNOVATION_DEFAULTS = {
    "wind_resistance": "medium",
    "growth_form": "herb",
    "mature_height_cm": 0,
    "root_type": "medium",
    "container_weight_kg": 0,
    "safety_level": "caution",
    "suitable_orientation": "",
    "max_floor_level": 3,
    "plant_tags": [],
    "plant_category": "foliage",
}


_VALID_ORIENTATIONS = ("east", "south", "west", "north")


def _validate_plant_innovation_fields(data: PlantAdminIn) -> None:
    """对 A1 新增的 8 个字段做范围校验，超范围返回 400 与中文提示。"""
    if data.mature_height_cm is not None and not (0 <= data.mature_height_cm <= 1000):
        raise HTTPException(400, "成熟株高需在 0–1000 cm 之间")
    if data.container_weight_kg is not None and not (0 <= data.container_weight_kg <= 500):
        raise HTTPException(400, "含盆土估重需在 0–500 kg 之间")
    if data.max_floor_level is not None and not (1 <= data.max_floor_level <= 5):
        raise HTTPException(400, "可承受最高楼层风环境需在 1–5 之间")
    # 适宜朝向：空值或 east/south/west/north 的逗号分隔列表（大小写敏感）。
    # 接口约定：丢弃空 token 并归一化（"east, south"→"east,south"，"east,"→"east"，"south,south"→"south"），不视为非法。
    if data.suitable_orientation is not None:
        raw = data.suitable_orientation.strip()
        if raw:
            tokens = [t for t in (x.strip() for x in raw.split(",")) if t]
            if not tokens:
                raise HTTPException(400, "适宜朝向仅支持 east/south/west/north，多个值用英文逗号分隔")
            seen: list[str] = []
            for t in tokens:
                if t not in _VALID_ORIENTATIONS:
                    raise HTTPException(400, "适宜朝向仅支持 east/south/west/north，多个值用英文逗号分隔")
                if t not in seen:
                    seen.append(t)
            data.suitable_orientation = ",".join(seen)


@router.get("/admin/plants", response_model=list[PlantAdminOut])
def admin_plants(q: str | None = Query(None), _: AdminUser = Depends(current_admin), db: Session = Depends(get_db)):
    stmt = select(PlantSpecies)
    if q: stmt = stmt.where(PlantSpecies.common_name.like(f"%{q}%"))
    species_list = list(db.scalars(stmt.order_by(PlantSpecies.id.desc())).all())
    cards = _contents(db, [species.id for species in species_list])
    return [_admin_plant_out(species, cards.get(species.id)) for species in species_list]


@router.post("/admin/plants", response_model=PlantAdminOut, status_code=201)
def create_admin_plant(data: PlantAdminIn, _: AdminUser = Depends(current_admin), db: Session = Depends(get_db)):
    if data.water_interval_min_days > data.water_interval_max_days: raise HTTPException(422, "最短浇水周期不能大于最长周期")
    if data.temperature_min > data.temperature_max: raise HTTPException(422, "最低温度不能大于最高温度")
    _validate_plant_innovation_fields(data)
    values = data.model_dump(exclude=set(_PLANT_CARD_FIELDS))
    for k, d in _PLANT_INNOVATION_DEFAULTS.items():
        if values.get(k) is None: values[k] = d
    species = PlantSpecies(**values)
    db.add(species); db.flush()
    card = PlantRecommendationCard(species_id=species.id, **data.model_dump(include=set(_PLANT_CARD_FIELDS)))
    db.add(card); db.commit(); db.refresh(species)
    return _admin_plant_out(species, card)


@router.put("/admin/plants/{plant_id}", response_model=PlantAdminOut)
def update_admin_plant(plant_id: int, data: PlantAdminIn, _: AdminUser = Depends(current_admin), db: Session = Depends(get_db)):
    if data.water_interval_min_days > data.water_interval_max_days: raise HTTPException(422, "最短浇水周期不能大于最长周期")
    if data.temperature_min > data.temperature_max: raise HTTPException(422, "最低温度不能大于最高温度")
    _validate_plant_innovation_fields(data)
    species = db.get(PlantSpecies, plant_id)
    if not species: raise HTTPException(404, "植物不存在")
    values = data.model_dump(exclude_unset=True)
    # 显式传 null 的新字段语义为「不修改」：pop 掉以保留数据库原值，
    # 避免 NOT NULL 列被打成 NULL 或把已配置数据回落成默认值。
    for k in list(values.keys()):
        if k in _PLANT_INNOVATION_DEFAULTS and values[k] is None:
            values.pop(k)
    card_fields = set(_PLANT_CARD_FIELDS)
    for key, value in values.items():
        if key not in card_fields: setattr(species, key, value)
    card = db.get(PlantRecommendationCard, plant_id)
    if not card:
        card = PlantRecommendationCard(species_id=plant_id); db.add(card)
    for key, value in values.items():
        if key in card_fields: setattr(card, key, value)
    db.commit(); db.refresh(species)
    return _admin_plant_out(species, card)


@router.delete("/admin/plants/{plant_id}", status_code=204)
def delete_admin_plant(plant_id: int, _: AdminUser = Depends(current_admin), db: Session = Depends(get_db)):
    species = db.get(PlantSpecies, plant_id)
    if not species: raise HTTPException(404, "植物不存在")
    references = db.scalar(select(UserPlant.id).where(UserPlant.species_id == plant_id).limit(1)) or db.scalar(select(SavedRecommendation.id).where(SavedRecommendation.species_id == plant_id).limit(1))
    if references: raise HTTPException(409, "该植物已被用户档案或收藏引用，不能删除；请改为下架")
    card = db.get(PlantRecommendationCard, plant_id)
    if card: db.delete(card)
    db.delete(species); db.commit()
    return Response(status_code=204)


# ==================== 花园配置数据（建设成本 + 搭配规则） ====================

def _cost_out(species: PlantSpecies, cost: PlantCostCatalog | None) -> PlantCostOut:
    if not cost:
        return PlantCostOut(species_id=species.id, common_name=species.common_name, plant_category=species.plant_category)
    return PlantCostOut(
        species_id=species.id, common_name=species.common_name, plant_category=species.plant_category,
        seedling_price=float(cost.seedling_price), pot_price=float(cost.pot_price),
        soil_price=float(cost.soil_price), install_price=float(cost.install_price),
        currency=cost.currency, updated_at=cost.updated_at,
    )


def _rule_out(rule: PlantPairRule, name_a: str, name_b: str) -> PlantPairRuleOut:
    return PlantPairRuleOut(
        id=rule.id, species_a_id=rule.species_a_id, species_a_name=name_a,
        species_b_id=rule.species_b_id, species_b_name=name_b,
        relation=rule.relation, reason=rule.reason, score_delta=rule.score_delta, updated_at=rule.updated_at,
    )


@router.get("/admin/plant-costs", response_model=list[PlantCostOut])
def admin_plant_costs(q: str | None = Query(None), _: AdminUser = Depends(current_admin), db: Session = Depends(get_db)):
    stmt = select(PlantSpecies).order_by(PlantSpecies.id)
    if q: stmt = stmt.where(PlantSpecies.common_name.like(f"%{q}%"))
    species_list = list(db.scalars(stmt).all())
    cost_rows = {r.species_id: r for r in db.scalars(select(PlantCostCatalog).where(PlantCostCatalog.species_id.in_([s.id for s in species_list]))).all()} if species_list else {}
    return [_cost_out(s, cost_rows.get(s.id)) for s in species_list]


@router.put("/admin/plant-costs/{species_id}", response_model=PlantCostOut)
def upsert_plant_cost(species_id: int, data: PlantCostIn, _: AdminUser = Depends(current_admin), db: Session = Depends(get_db)):
    for price in (data.seedling_price, data.pot_price, data.soil_price, data.install_price):
        if price < 0 or price > 99999:
            raise HTTPException(400, "价格需在 0～99999 之间")
    species = db.get(PlantSpecies, species_id)
    if not species: raise HTTPException(404, "植物不存在")
    row = db.get(PlantCostCatalog, species_id)
    if not row:
        row = PlantCostCatalog(species_id=species_id, currency="CNY"); db.add(row)
    row.seedling_price = data.seedling_price
    row.pot_price = data.pot_price
    row.soil_price = data.soil_price
    row.install_price = data.install_price
    row.currency = "CNY"
    db.commit(); db.refresh(row)
    return _cost_out(species, row)


@router.get("/admin/plant-pair-rules", response_model=list[PlantPairRuleOut])
def admin_plant_pair_rules(species_id: int | None = Query(None), relation: str | None = Query(None), q: str | None = Query(None), _: AdminUser = Depends(current_admin), db: Session = Depends(get_db)):
    if relation and relation not in garden_data.RELATIONS:
        raise HTTPException(400, "搭配关系仅支持 complementary/compatible/conflict")
    stmt = select(PlantPairRule).order_by(PlantPairRule.id)
    if species_id is not None:
        stmt = stmt.where(or_(PlantPairRule.species_a_id == species_id, PlantPairRule.species_b_id == species_id))
    if relation:
        stmt = stmt.where(PlantPairRule.relation == relation)
    rules = list(db.scalars(stmt).all())
    ids = {r.species_a_id for r in rules} | {r.species_b_id for r in rules}
    names = {s.id: s.common_name for s in db.scalars(select(PlantSpecies).where(PlantSpecies.id.in_(ids))).all()} if ids else {}
    result = [_rule_out(r, names.get(r.species_a_id, ""), names.get(r.species_b_id, "")) for r in rules]
    if q:
        result = [x for x in result if q in x.species_a_name or q in x.species_b_name or q in x.reason]
    return result


@router.post("/admin/plant-pair-rules", response_model=PlantPairRuleOut, status_code=201)
def create_plant_pair_rule(data: PlantPairRuleIn, _: AdminUser = Depends(current_admin), db: Session = Depends(get_db)):
    if not db.get(PlantSpecies, data.species_a_id) or not db.get(PlantSpecies, data.species_b_id):
        raise HTTPException(404, "植物不存在")
    if data.species_a_id == data.species_b_id:
        raise HTTPException(400, "不能与自身建立搭配规则")
    if data.relation not in garden_data.RELATIONS:
        raise HTTPException(400, "搭配关系仅支持 complementary/compatible/conflict")
    if not data.reason or not data.reason.strip():
        raise HTTPException(400, "请填写搭配理由")
    if data.score_delta is not None and not (-50 <= data.score_delta <= 50):
        raise HTTPException(400, "搭配分值需在 -50～50 之间")
    a, b = garden_data.normalize_pair(data.species_a_id, data.species_b_id)
    if db.scalar(select(PlantPairRule.id).where(PlantPairRule.species_a_id == a, PlantPairRule.species_b_id == b)):
        raise HTTPException(409, "该植物组合已存在搭配规则，请直接编辑已有规则")
    score = data.score_delta if data.score_delta is not None else garden_data.DEFAULT_SCORE_DELTA[data.relation]
    rule = PlantPairRule(species_a_id=a, species_b_id=b, relation=data.relation, reason=data.reason.strip(), score_delta=score)
    db.add(rule); db.commit(); db.refresh(rule)
    names = {s.id: s.common_name for s in db.scalars(select(PlantSpecies).where(PlantSpecies.id.in_([a, b]))).all()}
    return _rule_out(rule, names[a], names[b])


@router.put("/admin/plant-pair-rules/{rule_id}", response_model=PlantPairRuleOut)
def update_plant_pair_rule(rule_id: int, data: PlantPairRuleUpdateIn, _: AdminUser = Depends(current_admin), db: Session = Depends(get_db)):
    rule = db.get(PlantPairRule, rule_id)
    if not rule:
        raise HTTPException(404, "搭配规则不存在")
    if data.relation is None and data.reason is None and data.score_delta is None:
        raise HTTPException(400, "请提供要修改的内容")
    if data.relation is not None:
        if data.relation not in garden_data.RELATIONS:
            raise HTTPException(400, "搭配关系仅支持 complementary/compatible/conflict")
        rule.relation = data.relation
    if data.reason is not None:
        if not data.reason.strip():
            raise HTTPException(400, "请填写搭配理由")
        rule.reason = data.reason.strip()
    if data.score_delta is not None:
        if not (-50 <= data.score_delta <= 50):
            raise HTTPException(400, "搭配分值需在 -50～50 之间")
        rule.score_delta = data.score_delta
    db.commit(); db.refresh(rule)
    names = {s.id: s.common_name for s in db.scalars(select(PlantSpecies).where(PlantSpecies.id.in_([rule.species_a_id, rule.species_b_id]))).all()}
    return _rule_out(rule, names[rule.species_a_id], names[rule.species_b_id])


@router.delete("/admin/plant-pair-rules/{rule_id}", status_code=204)
def delete_plant_pair_rule(rule_id: int, _: AdminUser = Depends(current_admin), db: Session = Depends(get_db)):
    rule = db.get(PlantPairRule, rule_id)
    if not rule:
        raise HTTPException(404, "搭配规则不存在")
    db.delete(rule); db.commit()
    return Response(status_code=204)


# ==================== 微信订阅消息发送（供定时任务调用，不是 HTTP 接口） ====================

_SUBSCRIBE_TEMPLATE_ID = "gMcTRqn6EST2x2gMaNCKGGJLzadLGQWAnzv7Uwp-VdQ"
_wechat_token_cache: dict = {"token": None, "expires_at": 0}


def _get_wechat_access_token() -> str | None:
    settings = get_settings()
    if not settings.wechat_app_id or not settings.wechat_app_secret:
        return None
    now = _time.time()
    if _wechat_token_cache["token"] and _wechat_token_cache["expires_at"] > now + 60:
        return _wechat_token_cache["token"]
    try:
        resp = httpx.get("https://api.weixin.qq.com/cgi-bin/token", params={
            "grant_type": "client_credential",
            "appid": settings.wechat_app_id,
            "secret": settings.wechat_app_secret,
        }, timeout=10.0)
        data = resp.json()
        token = data.get("access_token")
        if not token:
            return None
        _wechat_token_cache["token"] = token
        _wechat_token_cache["expires_at"] = now + data.get("expires_in", 7200)
        return token
    except Exception:
        return None


def _truncate(text: str, limit: int = 20) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


_CARE_TYPE_LABEL = {"watering": "浇水", "setup": "检查摆放位置", "overdue": "逾期提醒", "stage": "生长阶段", "check_shade": "检查遮阴", "check_cold": "检查防寒", "check_fix": "检查花盆固定", "weather": "天气风险", "checkup": "复查"}


def _send_care_reminder(openid: str, plant_name: str, care_type: str, remark: str, remind_time: datetime) -> bool:
    token = _get_wechat_access_token()
    if not token:
        return False
    payload = {
        "touser": openid,
        "template_id": _SUBSCRIBE_TEMPLATE_ID,
        "page": "pages/home/index",
        "data": {
            "thing1": {"value": _truncate(plant_name)},
            "thing2": {"value": _truncate(_CARE_TYPE_LABEL.get(care_type, care_type))},
            "thing4": {"value": _truncate(remark or "该照顾一下它啦")},
            "time3": {"value": remind_time.strftime("%Y-%m-%d %H:%M")},
        },
    }
    try:
        resp = httpx.post(
            "https://api.weixin.qq.com/cgi-bin/message/subscribe/send",
            params={"access_token": token}, json=payload, timeout=10.0,
        )
        return resp.json().get("errcode") == 0
    except Exception:
        return False


def run_reminder_scan() -> None:
    """定时任务入口：扫描所有开启提醒、已授权、且在允许时间段内的用户，把到期任务推送出去。
    main.py 里用 APScheduler 每 5 分钟调用一次。"""
    db = SessionLocal()
    try:
        now = datetime.now()
        current_hm = now.strftime("%H:%M")
        settings_list = db.scalars(
            select(NotificationSetting).where(NotificationSetting.enabled == True, NotificationSetting.subscribed == True)
        ).all()
        for setting in settings_list:
            if not (setting.start_time <= current_hm <= setting.end_time):
                continue
            user = db.get(User, setting.user_id)
            if not user:
                continue
            # ---- 逾期二次提醒（每用户每天最多一次） ----
            today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
            overdue_count = db.scalar(
                select(func.count()).select_from(CareTask).join(UserPlant).where(
                    UserPlant.user_id == user.id,
                    UserPlant.archived == False,
                    UserPlant.reminder_enabled == True,
                    CareTask.status.in_(("pending", "postponed")),
                    CareTask.scheduled_at < today_start,
                    CareTask.reminder_sent_at.is_not(None),
                )
            ) or 0
            if overdue_count > 0:
                already_sent_today = setting.last_overdue_reminder_at is not None and setting.last_overdue_reminder_at.date() == now.date()
                if not already_sent_today:
                    sent = _send_care_reminder(user.openid, "你的植物", "overdue", f"有 {overdue_count} 项养护逾期，建议今天补做", now)
                    if sent:
                        setting.last_overdue_reminder_at = now
                        db.commit()
            # ---- 原到期首次提醒分支（保持不变） ----
            due_before = now + timedelta(minutes=setting.advance_minutes)
            tasks = db.scalars(
                select(CareTask).join(UserPlant).where(
                    UserPlant.user_id == user.id,
                    UserPlant.archived == False,
                    UserPlant.reminder_enabled == True,
                    CareTask.status == "pending",
                    CareTask.reminder_sent_at.is_(None),
                    CareTask.scheduled_at <= due_before,
                )
            ).all()
            for task in tasks:
                plant = db.get(UserPlant, task.user_plant_id)
                if not plant: continue
                sent = _send_care_reminder(user.openid, plant.nickname, task.care_type, task.note, task.scheduled_at)
                if sent:
                    task.reminder_sent_at = now
                    db.commit()
    finally:
        db.close()


def run_care_lifecycle_scan() -> None:
    """生长阶段切换扫描：同步阶段、重排任务、推送阶段提醒。
    main.py 里用 APScheduler 每 6 小时调用一次。"""
    db = SessionLocal()
    try:
        now = datetime.now()
        current_hm = now.strftime("%H:%M")
        plants = list(db.scalars(select(UserPlant).where(UserPlant.archived == False).order_by(UserPlant.id)).all())
        user_ids = {p.user_id for p in plants}
        users = {u.id: u for u in db.scalars(select(User).where(User.id.in_(user_ids))).all()} if user_ids else {}
        settings = {s.user_id: s for s in db.scalars(select(NotificationSetting).where(NotificationSetting.user_id.in_(user_ids))).all()} if user_ids else {}
        for plant in plants:
            species = db.get(PlantSpecies, plant.species_id) if plant.species_id else None
            old_stage = plant.growth_stage
            result = _sync_plant_stage(db, plant, species, now=now, commit=False)
            changed = old_stage != result["stage"]

            if changed:
                if plant.stage_notified_at is None:
                    plant.stage_notified_at = now - timedelta(seconds=1)
                task_planner.regenerate_plant_tasks(db, plant, species, now=now)
            elif plant.stage_notified_at is None:
                # 存量植物：初始化 stage_notified_at，不推送不重排
                plant.stage_notified_at = plant.stage_started_at or now

            # 阶段提醒判定
            pending = plant.stage_notified_at is not None and plant.stage_started_at is not None and plant.stage_notified_at < plant.stage_started_at
            if not pending:
                continue
            user = users.get(plant.user_id)
            if not user:
                plant.stage_notified_at = plant.stage_started_at
                continue
            setting = settings.get(plant.user_id)
            if (not setting) or (not setting.enabled) or (not setting.subscribed) or (not plant.reminder_enabled):
                plant.stage_notified_at = plant.stage_started_at
                continue
            if not (setting.start_time <= current_hm <= setting.end_time):
                continue  # 保持 pending，时段内再发
            sent = _send_care_reminder(user.openid, plant.nickname, "stage", f"进入{result['label']}，养护节奏已调整", now)
            if sent:
                plant.stage_notified_at = now
        db.commit()
    finally:
        db.close()


def run_weather_risk_scan() -> dict:
    """特殊天气主动推送 + 可执行检查任务，返回 {"pushed": int, "tasks": int, "errors": int}。"""
    from backend.app.services.dynamic_care import ensure_risk_tasks
    now = datetime.now()
    current_hm = now.strftime("%H:%M")
    settings = get_settings()
    thresholds = {
        "rain_mm": settings.weather_rain_mm, "heat_c": settings.weather_heat_c,
        "cold_c": settings.weather_cold_c, "wind_level": settings.weather_wind_level,
    }
    pushed = 0
    tasks_created = 0
    errors = 0
    db = SessionLocal()
    try:
        plants = list(db.scalars(select(UserPlant).where(UserPlant.archived == False, UserPlant.reminder_enabled == True).order_by(UserPlant.id)).all())
        if not plants:
            return {"pushed": 0, "tasks": 0, "errors": 0}
        user_ids = {p.user_id for p in plants}
        users = {u.id: u for u in db.scalars(select(User).where(User.id.in_(user_ids))).all()} if user_ids else {}
        setting_rows = db.scalars(select(NotificationSetting).where(NotificationSetting.user_id.in_(user_ids))).all() if user_ids else []
        setting_map = {s.user_id: s for s in setting_rows}

        def city_for(uid: int) -> str:
            s = setting_map.get(uid)
            city = (s.city or "").strip() if s and s.city else ""
            return city or settings.weather_city or "南宁"

        # 按城市分组取天气（同轮同城只调一次）
        from backend.app import api as api_module
        city_weather: dict[str, tuple] = {}
        city_errors = [0]

        def weather_for(city: str) -> tuple:
            if city not in city_weather:
                try:
                    city_weather[city] = api_module._weather_days(city, settings.weather_key)
                except Exception:
                    city_weather[city] = (None, None, False)
                    city_errors[0] += 1
            return city_weather[city]

        # 按 user_id 升序处理
        for uid in sorted(user_ids):
            try:
                user = users.get(uid)
                setting = setting_map.get(uid)
                city = city_for(uid)
                w_today, w_tomorrow, _ = weather_for(city)
                if w_today is None or w_tomorrow is None:
                    continue
                user_plants = [p for p in plants if p.user_id == uid]
                for plant in user_plants:
                    species = db.get(PlantSpecies, plant.species_id) if plant.species_id else None
                    factors = weather_factors.compute_factors(w_today, w_tomorrow, species=species, thresholds=thresholds)
                    tasks_created += ensure_risk_tasks(db, plant, factors, now)
                # 风险汇总推送
                city_factors = weather_factors.compute_factors(w_today, w_tomorrow, species=None, thresholds=thresholds)
                risk_types = [f["type"] for f in city_factors]
                if risk_types and user and user.openid and setting and setting.enabled and setting.subscribed \
                        and setting.start_time <= current_hm <= setting.end_time \
                        and (setting.last_risk_reminder_at is None or setting.last_risk_reminder_at.date() != now.date()):
                    names = {"rain": "降雨", "heat": "高温", "cold": "低温", "wind": "大风"}
                    advice = {"rain": "避雨排水", "heat": "遮阴补水", "cold": "防寒保温", "wind": "固定花盆"}
                    remark = "、".join(names[t] for t in risk_types) + "天气，注意" + advice[risk_types[0]]
                    sent = _send_care_reminder(user.openid, city, "weather", remark, now)
                    if sent:
                        setting.last_risk_reminder_at = now
                        pushed += 1
                db.commit()
            except Exception:
                db.rollback()
                errors += 1
        errors += city_errors[0]
    finally:
        db.close()
    return {"pushed": pushed, "tasks": tasks_created, "errors": errors}
