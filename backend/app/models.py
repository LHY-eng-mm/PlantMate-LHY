from datetime import date, datetime
from decimal import Decimal
from sqlalchemy import BigInteger, Boolean, Date, DateTime, Double, ForeignKey, Integer, JSON, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.mysql import TINYINT
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .core.database import Base


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    openid: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    nickname: Mapped[str] = mapped_column(String(64), default="微信用户")
    avatar_url: Mapped[str | None] = mapped_column(String(512))
    status: Mapped[str] = mapped_column(String(24), default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class PlantSpecies(Base):
    __tablename__ = "plant_species"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    common_name: Mapped[str] = mapped_column(String(80), index=True)
    scientific_name: Mapped[str] = mapped_column(String(160))
    family_name: Mapped[str | None] = mapped_column(String(100))
    difficulty: Mapped[str] = mapped_column(String(20))
    light_level: Mapped[str] = mapped_column(String(30))
    water_interval_min_days: Mapped[int] = mapped_column(Integer)
    water_interval_max_days: Mapped[int] = mapped_column(Integer)
    temperature_min: Mapped[int] = mapped_column(Integer)
    temperature_max: Mapped[int] = mapped_column(Integer)
    pet_safe: Mapped[bool] = mapped_column(Boolean, default=False)
    toxicity_note: Mapped[str | None] = mapped_column(String(255))
    care_summary: Mapped[str] = mapped_column(Text)
    source_url: Mapped[str | None] = mapped_column(String(512))
    status: Mapped[str] = mapped_column(String(20), default="published")
    # 住宅环境 + 生长特征 + 种植安全（新增，见 database/migration_innovation_1.sql）
    wind_resistance: Mapped[str] = mapped_column(String(20), default="medium")
    growth_form: Mapped[str] = mapped_column(String(20), default="herb")
    mature_height_cm: Mapped[int] = mapped_column(Integer, default=0)
    root_type: Mapped[str] = mapped_column(String(20), default="medium")
    container_weight_kg: Mapped[int] = mapped_column(Integer, default=0)
    safety_level: Mapped[str] = mapped_column(String(20), default="caution")
    suitable_orientation: Mapped[str] = mapped_column(String(64), default="")
    max_floor_level: Mapped[int] = mapped_column(Integer, default=3)
    # 标签 + 分类（新增，见 database/migration_innovation_1b.sql）
    plant_tags: Mapped[list] = mapped_column(JSON, default=list)
    plant_category: Mapped[str] = mapped_column(String(24), default="foliage")


class UserPlant(Base):
    __tablename__ = "user_plants"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    species_id: Mapped[int | None] = mapped_column(ForeignKey("plant_species.id"), nullable=True)
    custom_species_name: Mapped[str | None] = mapped_column(String(80))
    nickname: Mapped[str] = mapped_column(String(80))
    location_name: Mapped[str] = mapped_column(String(80))
    acquired_on: Mapped[date | None] = mapped_column(Date)
    health_status: Mapped[str] = mapped_column(String(24), default="healthy")
    photo_url: Mapped[str | None] = mapped_column(String(512))
    reminder_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    archived: Mapped[bool] = mapped_column(Boolean, default=False)
    source_scheme_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True, index=True)
    growth_stage: Mapped[str] = mapped_column(String(16), nullable=False, default="settling", server_default="settling")
    stage_started_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_health_check_at: Mapped[datetime | None] = mapped_column(DateTime)
    stage_notified_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    species: Mapped[PlantSpecies | None] = relationship()


class CareTask(Base):
    __tablename__ = "care_tasks"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_plant_id: Mapped[int] = mapped_column(ForeignKey("user_plants.id"), index=True)
    care_type: Mapped[str] = mapped_column(String(24))
    scheduled_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    status: Mapped[str] = mapped_column(String(24), default="pending")
    note: Mapped[str | None] = mapped_column(String(255))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    reminder_sent_at: Mapped[datetime | None] = mapped_column(DateTime)
    planned_stage: Mapped[str | None] = mapped_column(String(16))
    cycle_factor: Mapped[float | None] = mapped_column(Double)
    source: Mapped[str | None] = mapped_column(String(24))


class PersonalizedCarePlan(Base):
    __tablename__ = "personalized_care_plans"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_plant_id: Mapped[int] = mapped_column(ForeignKey("user_plants.id"), unique=True, index=True)
    watering_days: Mapped[int | None] = mapped_column(Integer)
    fertilizing_days: Mapped[int | None] = mapped_column(Integer)
    pruning_days: Mapped[int | None] = mapped_column(Integer)
    repotting_days: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class AIConversation(Base):
    __tablename__ = "ai_conversations"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(120), default="新的养护咨询")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class AIConversationMessage(Base):
    __tablename__ = "ai_conversation_messages"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("ai_conversations.id"), index=True)
    role: Mapped[str] = mapped_column(String(16))
    content: Mapped[str] = mapped_column(Text)
    source: Mapped[str | None] = mapped_column(String(24))
    sources_json: Mapped[list | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class RecommendationProfile(Base):
    __tablename__ = "recommendation_profiles"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, index=True)
    answers: Mapped[dict] = mapped_column(JSON)
    result_species_ids: Mapped[list] = mapped_column(JSON)
    completed_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class QuestionnaireQuestion(Base):
    __tablename__ = "questionnaire_questions"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(160))
    description: Mapped[str | None] = mapped_column(String(255))
    icon: Mapped[str] = mapped_column(String(16), default="🌱")
    weight: Mapped[Decimal] = mapped_column(Numeric(6, 4), default=Decimal("0.1000"))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)


class QuestionnaireOption(Base):
    __tablename__ = "questionnaire_options"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("questionnaire_questions.id"), index=True)
    code: Mapped[str] = mapped_column(String(64))
    label: Mapped[str] = mapped_column(String(120))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    # 新题目的动态得分：{"植物ID": 分数}。既有十题继续使用成熟的内置匹配公式。
    plant_scores: Mapped[dict] = mapped_column(JSON, default=dict)


class RecommendationAlgorithmConfig(Base):
    __tablename__ = "recommendation_algorithm_config"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    parameters: Mapped[dict] = mapped_column(JSON)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class EnvironmentProfile(Base):
    __tablename__ = "user_environment_answers"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, index=True)
    room: Mapped[str] = mapped_column(String(20))
    light: Mapped[str] = mapped_column(String(20))
    direct_sun: Mapped[str] = mapped_column(String(20))
    ventilation: Mapped[str] = mapped_column(String(20))
    experience: Mapped[str] = mapped_column(String(20))
    care_time: Mapped[str] = mapped_column(String(20))
    watering: Mapped[str] = mapped_column(String(20))
    has_pet: Mapped[bool] = mapped_column(Boolean, default=False)
    temperature: Mapped[str] = mapped_column(String(20))
    preference: Mapped[str] = mapped_column(String(20))
    # 住宅环境补充字段（新增，均可空，旧数据不回填）
    floor_level: Mapped[str | None] = mapped_column(String(10))
    orientation: Mapped[str | None] = mapped_column(String(20))
    wind_exposure: Mapped[str | None] = mapped_column(String(10))
    railing_safety: Mapped[str | None] = mapped_column(String(10))
    garden_area_sqm: Mapped[int | None] = mapped_column(Integer)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class SavedRecommendation(Base):
    __tablename__ = "saved_recommendations"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    species_id: Mapped[int] = mapped_column(ForeignKey("plant_species.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    species: Mapped[PlantSpecies] = relationship()


class PlantRecommendationCard(Base):
    __tablename__ = "plant_recommendation_cards"
    species_id: Mapped[int] = mapped_column(ForeignKey("plant_species.id"), primary_key=True)
    subtitle: Mapped[str] = mapped_column(String(120))
    badge: Mapped[str] = mapped_column(String(40))
    intro: Mapped[str] = mapped_column(Text)
    light_care: Mapped[str] = mapped_column(Text)
    water_care: Mapped[str] = mapped_column(Text)
    temperature_care: Mapped[str] = mapped_column(Text)
    fertilizer_care: Mapped[str] = mapped_column(Text)
    pruning_care: Mapped[str] = mapped_column(Text)
    tip: Mapped[str] = mapped_column(Text)
    image_key: Mapped[str] = mapped_column(String(80), default="plant-default")
    theme_code: Mapped[str] = mapped_column(String(24), default="forest")
    recommendation_stars: Mapped[int] = mapped_column(Integer, default=4)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class AdminUser(Base):
    __tablename__ = "admin_users"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    display_name: Mapped[str] = mapped_column(String(64))
    role_code: Mapped[str] = mapped_column(String(40), default="super_admin")
    status: Mapped[str] = mapped_column(String(20), default="active")


class NotificationSetting(Base):
    __tablename__ = "notification_settings"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, index=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    subscribed: Mapped[bool] = mapped_column(Boolean, default=False)
    start_time: Mapped[str] = mapped_column(String(5), default="09:00")
    end_time: Mapped[str] = mapped_column(String(5), default="21:00")
    advance_minutes: Mapped[int] = mapped_column(Integer, default=0)
    city: Mapped[str | None] = mapped_column(String(40))
    last_overdue_reminder_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_risk_reminder_at: Mapped[datetime | None] = mapped_column(DateTime)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class GardenPlanScheme(Base):
    __tablename__ = "garden_plan_schemes"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), nullable=False, index=True)
    batch_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    tier: Mapped[str] = mapped_column(String(16), nullable=False)
    name: Mapped[str | None] = mapped_column(String(32))
    budget_limit: Mapped[int | None] = mapped_column(Integer)
    landscape_level: Mapped[int | None] = mapped_column(TINYINT)
    total_price: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    landscape_score: Mapped[Decimal | None] = mapped_column(Numeric(3, 1))
    difficulty: Mapped[str | None] = mapped_column(String(8))
    difficulty_score: Mapped[int | None] = mapped_column(Integer)
    adaptation_score: Mapped[int | None] = mapped_column(Integer)
    pair_score: Mapped[int | None] = mapped_column(Integer)
    pet_safe: Mapped[bool | None] = mapped_column(Boolean)
    budget_breakdown: Mapped[dict | None] = mapped_column(JSON)
    score_breakdown: Mapped[dict | None] = mapped_column(JSON)
    pair_warnings: Mapped[list | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    applied_at: Mapped[datetime | None] = mapped_column(DateTime)
    items: Mapped[list["GardenPlanItem"]] = relationship(back_populates="scheme", cascade="all, delete-orphan")


class GardenPlanItem(Base):
    __tablename__ = "garden_plan_items"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    scheme_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("garden_plan_schemes.id", ondelete="CASCADE"), nullable=False, index=True)
    species_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("plant_species.id"), nullable=False)
    layer: Mapped[str | None] = mapped_column(String(8))
    zone: Mapped[str | None] = mapped_column(String(8))
    grid_x: Mapped[int | None] = mapped_column(TINYINT)
    grid_y: Mapped[int | None] = mapped_column(TINYINT)
    count: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    subtotal: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    pair_note: Mapped[str | None] = mapped_column(String(255))
    scheme: Mapped["GardenPlanScheme"] = relationship(back_populates="items")


class PlantCostCatalog(Base):
    __tablename__ = "plant_cost_catalog"
    species_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("plant_species.id"), primary_key=True)
    seedling_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0"))
    pot_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0"))
    soil_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0"))
    install_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0"))
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="CNY")
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class PlantPairRule(Base):
    __tablename__ = "plant_pair_rules"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    species_a_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("plant_species.id"), nullable=False)
    species_b_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("plant_species.id"), nullable=False)
    relation: Mapped[str] = mapped_column(String(16), nullable=False)
    reason: Mapped[str] = mapped_column(String(255), nullable=False)
    score_delta: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class PlantGrowthRecord(Base):
    __tablename__ = "plant_growth_records"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), index=True)
    user_plant_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("user_plants.id"), index=True)
    record_date: Mapped[date] = mapped_column(Date)
    photo_url: Mapped[str | None] = mapped_column(String(512))
    height_cm: Mapped[float | None] = mapped_column(Double)
    note: Mapped[str | None] = mapped_column(String(255))
    stage: Mapped[str | None] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class TaskAdjustment(Base):
    __tablename__ = "care_task_adjustments"
    __table_args__ = (UniqueConstraint("task_id", "factor_type", "adjust_date", name="uq_task_factor_date"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    user_plant_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    factor_type: Mapped[str] = mapped_column(String(20), nullable=False)
    reason: Mapped[str] = mapped_column(String(120), nullable=False)
    before_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    after_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    adjust_date: Mapped[date] = mapped_column(Date, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    reverted_at: Mapped[datetime | None] = mapped_column(DateTime)


class KnowledgeChunk(Base):
    __tablename__ = "knowledge_chunks"
    __table_args__ = (UniqueConstraint("title", "chunk_type", name="uk_kc_title_type"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    chunk_type: Mapped[str] = mapped_column(String(24), nullable=False)
    species_id: Mapped[int | None] = mapped_column(BigInteger)
    source_label: Mapped[str] = mapped_column(String(120), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(512))
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class RecognitionJob(Base):
    __tablename__ = "recognition_jobs"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), index=True)
    image_path: Mapped[str] = mapped_column(String(512))
    status: Mapped[str] = mapped_column(String(24), default="pending")
    candidates: Mapped[list | None] = mapped_column(JSON, nullable=True)
    confidence: Mapped[float | None] = mapped_column(Numeric(5, 4), nullable=True)
    selected_species_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class DiagnosisJob(Base):
    __tablename__ = "diagnosis_jobs"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))
    user_plant_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("user_plants.id"), nullable=True)
    recognition_job_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    followup_task_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    status: Mapped[str] = mapped_column(String(24))
    symptoms: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    result: Mapped[list | dict | None] = mapped_column(JSON, nullable=True)
    confidence: Mapped[float | None] = mapped_column(Numeric(5, 4), nullable=True)
    severity: Mapped[str | None] = mapped_column(String(20), nullable=True)
    review_status: Mapped[str] = mapped_column(String(24), default="not_required")
    review_note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    reviewed_by: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    admin_user_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    object_type: Mapped[str] = mapped_column(String(80), nullable=False)
    object_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    before_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    after_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    ip: Mapped[str | None] = mapped_column(String(45), nullable=True)
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
