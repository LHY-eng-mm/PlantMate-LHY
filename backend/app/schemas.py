from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: int
    is_new_user: bool = False


class DevLoginIn(BaseModel):
    nickname: str = Field(default="演示用户", max_length=64)


class WechatLoginIn(BaseModel):
    code: str = Field(min_length=1, max_length=128)
    nickname: str | None = Field(default=None, max_length=64)
    avatar_url: str | None = Field(default=None, max_length=512)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    nickname: str
    avatar_url: str | None
    created_at: datetime


class UserUpdateIn(BaseModel):
    nickname: str | None = Field(default=None, max_length=64)
    avatar_url: str | None = Field(default=None, max_length=512)


class AdminLoginIn(BaseModel):
    username: str
    password: str


class PlantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int; common_name: str; scientific_name: str; family_name: str | None
    difficulty: str; light_level: str; water_interval_min_days: int; water_interval_max_days: int
    temperature_min: int; temperature_max: int; pet_safe: bool; toxicity_note: str | None
    care_summary: str; source_url: str | None
    light_care: str | None = None
    # 精准选配新增字段（见 migration_innovation_1.sql）
    wind_resistance: str | None = None
    growth_form: str | None = None
    mature_height_cm: int | None = None
    root_type: str | None = None
    container_weight_kg: int | None = None
    safety_level: str | None = None
    suitable_orientation: str | None = None
    max_floor_level: int | None = None
    # A3 标签 + 分类（可选，向后兼容旧客户端）
    plant_tags: list | None = None
    plant_category: str | None = None


class PlantListOut(PlantOut):
    image_key: str | None = None


class PlantAdminIn(BaseModel):
    common_name: str = Field(min_length=1, max_length=80)
    scientific_name: str = Field(min_length=1, max_length=160)
    family_name: str | None = Field(default=None, max_length=100)
    difficulty: str = Field(min_length=1, max_length=20)
    light_level: str = Field(min_length=1, max_length=30)
    water_interval_min_days: int = Field(ge=1, le=90)
    water_interval_max_days: int = Field(ge=1, le=90)
    temperature_min: int = Field(ge=-20, le=50)
    temperature_max: int = Field(ge=-20, le=50)
    pet_safe: bool = False
    toxicity_note: str | None = Field(default=None, max_length=255)
    care_summary: str = Field(min_length=1)
    source_url: str | None = Field(default=None, max_length=512)
    status: str = Field(default="published", pattern="^(published|draft|archived)$")
    subtitle: str = Field(default="适合室内陪伴的绿色朋友", max_length=120)
    badge: str = Field(default="新手友好", max_length=40)
    intro: str = ""
    light_care: str = ""
    water_care: str = ""
    temperature_care: str = ""
    fertilizer_care: str = ""
    pruning_care: str = ""
    tip: str = ""
    image_key: str = Field(default="plant-default", max_length=80)
    theme_code: str = Field(default="forest", max_length=24)
    recommendation_stars: int = Field(default=4, ge=1, le=5)
    # 精准选配新增字段（可选，带默认值）
    wind_resistance: str | None = Field(default="medium", pattern="^(weak|medium|strong)$")
    growth_form: str | None = Field(default="herb", pattern="^(herb|shrub|tree|vine|succulent)$")
    mature_height_cm: int | None = Field(default=0)
    root_type: str | None = Field(default="medium", pattern="^(shallow|medium|deep)$")
    container_weight_kg: int | None = Field(default=0)
    safety_level: str | None = Field(default="caution", pattern="^(safe|caution|restricted)$")
    suitable_orientation: str | None = Field(default="", max_length=64)
    max_floor_level: int | None = Field(default=3)
    # A3 标签 + 分类（默认值，可省略）
    plant_tags: list[str] | None = None
    plant_category: str | None = Field(default="foliage", max_length=24)


class PlantAdminOut(PlantAdminIn):
    id: int


class UserPlantCreate(BaseModel):
    species_id: int | None = None
    custom_species_name: str | None = Field(default=None, max_length=80)
    nickname: str = Field(min_length=1, max_length=80)
    location_name: str = Field(min_length=1, max_length=80)
    acquired_on: date | None = None


class UserPlantUpdateIn(BaseModel):
    nickname: str | None = Field(default=None, min_length=1, max_length=80)
    location_name: str | None = Field(default=None, min_length=1, max_length=80)


class UserPlantOut(BaseModel):
    id: int
    species_id: int | None
    species_name: str
    nickname: str
    location_name: str
    acquired_on: date | None
    health_status: str
    archived: bool
    created_at: datetime
    photo_url: str | None
    image_key: str
    reminder_enabled: bool
    care_days: int
    water_interval_min_days: int | None = None
    water_interval_max_days: int | None = None
    fertilizer_frequency: str
    personalized_care: bool = False
    growth_stage: str = "settling"
    stage_label: str = ""
    stage_tip: str = ""
    stage_started_at: datetime | None = None
    last_health_check_at: datetime | None = None


class PersonalizedCarePlanIn(BaseModel):
    watering_days: int | None = Field(default=None, ge=1, le=90)
    fertilizing_days: int | None = Field(default=None, ge=7, le=180)
    pruning_days: int | None = Field(default=None, ge=7, le=365)
    repotting_days: int | None = Field(default=None, ge=30, le=730)


class PersonalizedCarePlanOut(PersonalizedCarePlanIn):
    enabled: bool


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int; user_plant_id: int; care_type: str; scheduled_at: datetime; status: str; note: str | None; completed_at: datetime | None


class TaskAdjustmentBrief(BaseModel):
    adjustment_id: int
    factor_type: str
    reason: str
    before_at: datetime
    after_at: datetime


class TaskItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    care_type: str
    scheduled_at: datetime
    status: str
    note: str | None
    completed_at: datetime | None
    is_overdue: bool = False
    overdue_days: int = 0
    catch_up_hint: str = ""
    adjustment: TaskAdjustmentBrief | None = None


class TaskGroupOut(BaseModel):
    user_plant_id: int
    nickname: str
    image_key: str
    tasks: list[TaskItem]
    overdue_count: int = 0


class TaskCatchUpIn(BaseModel):
    task_ids: list[int]
    strategy: str


class CatchUpOut(BaseModel):
    strategy: str
    success_ids: list[int] = []
    cancelled_ids: list[int] = []
    unchanged_ids: list[int] = []


class TaskPostponeIn(BaseModel):
    scheduled_at: datetime


class TaskSkipIn(BaseModel):
    reason: str | None = Field(default=None, max_length=255)


class WeatherDayOut(BaseModel):
    text: str
    temp_min: int
    temp_max: int
    wind_level: int
    rain_mm: float


class WeatherRiskOut(BaseModel):
    type: str
    level: str
    title: str
    desc: str
    action: str = ""


class WeatherAffectedTaskOut(BaseModel):
    task_id: int
    nickname: str
    action_label: str
    scheduled_at: str
    reason: str


class WeatherFactorOut(BaseModel):
    type: str
    care_types: list[str]
    interval_factor: float
    shift_hours: int
    risk_level: str
    days: int
    reason: str


class CareSavingsOut(BaseModel):
    saved_watering_count: int = 0
    estimated_water_liters: float = 0.0
    adjusted_task_count: int = 0
    reverted_count: int = 0


class WeatherOverviewOut(BaseModel):
    city: str
    updated_at: str
    is_demo: bool
    today: WeatherDayOut
    tomorrow: WeatherDayOut
    risks: list[WeatherRiskOut]
    affected_tasks: list[WeatherAffectedTaskOut]
    factors: list[WeatherFactorOut] = []
    savings: CareSavingsOut | None = None


class WxacodeIn(BaseModel):
    page: str = "pages/home/index"
    scene: str = "share"


class WxacodeOut(BaseModel):
    image_url: str


class QuestionnaireIn(BaseModel):
    # 兼容旧版固定请求，同时允许新版小程序提交任意动态题目。
    answers: dict[str, str | bool] | None = None
    room: str | None = None; light: str | None = None; direct_sun: str | None = None
    ventilation: str | None = None; experience: str | None = None; care_time: str | None = None
    watering: str | None = None; has_pet: bool | None = None; temperature: str | None = None
    preference: str | None = None


class EnvironmentProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    room: str
    light: str
    direct_sun: str
    ventilation: str
    experience: str
    care_time: str
    watering: str
    has_pet: bool
    temperature: str
    preference: str
    # 住宅环境补充字段（全部 Optional，旧数据不回填）
    floor_level: str | None = None
    orientation: str | None = None
    wind_exposure: str | None = None
    railing_safety: str | None = None
    garden_area_sqm: int | None = None
    updated_at: datetime


class RecommendationCard(BaseModel):
    plant: PlantOut
    score: int
    reasons: list[str]
    image_key: str
    care_details: dict[str, str]
    saved: bool = False
    subtitle: str = ""
    badge: str = ""
    intro: str = ""
    theme_code: str = "forest"
    recommendation_stars: int = 4
    adaptation_tags: list[str] = []
    safety_note: str = ""
    adaptation_score: int | None = None


class RecommendationStatusOut(BaseModel):
    completed: bool
    saved_count: int


class AskAIIn(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    conversation_id: int | None = None


class AISourceOut(BaseModel):
    title: str
    snippet: str
    score: int = Field(ge=0, le=100)


class AskAIOut(BaseModel):
    answer: str
    source: str
    conversation_id: int
    sources: list[AISourceOut] = []
    retrieval_count: int = 0


class AIConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    created_at: datetime
    updated_at: datetime


class AIConversationMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    role: str
    content: str
    source: str | None
    created_at: datetime
    sources: list[AISourceOut] = []


class NotificationSettingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    enabled: bool
    subscribed: bool
    start_time: str
    end_time: str
    advance_minutes: int
    city: str | None = None


class NotificationSettingIn(BaseModel):
    enabled: bool
    start_time: str = Field(pattern=r"^\d{2}:\d{2}$")
    end_time: str = Field(pattern=r"^\d{2}:\d{2}$")
    advance_minutes: int = Field(ge=0, le=1440)
    city: str | None = Field(default=None, max_length=40)


class SubscribeAckIn(BaseModel):
    granted: bool


class PlantReminderIn(BaseModel):
    reminder_enabled: bool


class GardenBudgetOut(BaseModel):
    plant: int
    pot: int
    soil: int
    install: int


class GardenBudgetAmountOut(BaseModel):
    plant: float
    pot: float
    soil: float
    install: float


class GardenPlantItemOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    species_id: int = Field(alias="speciesId")
    name: str
    image: str
    image_key: str = Field(alias="imageKey")
    layer: str
    count: int
    pet_safe: bool = Field(alias="petSafe")
    zone: str | None = None
    grid_x: int | None = Field(default=None, alias="gridX")
    grid_y: int | None = Field(default=None, alias="gridY")
    unit_price: float | None = Field(default=None, alias="unitPrice")
    subtotal: float | None = Field(default=None, alias="subtotal")
    pair_note: str | None = Field(default=None, alias="pairNote")


class GardenPlanOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    id: str
    scheme_id: int | None = Field(default=None, alias="schemeId")
    tier: str
    name: str
    price: int
    layer_count: int = Field(alias="layerCount")
    total_count: int = Field(alias="totalCount")
    species_count: int = Field(alias="speciesCount")
    landscape: float
    difficulty: str
    pet_safe: bool = Field(alias="petSafe")
    plants: list[GardenPlantItemOut]
    budget: GardenBudgetOut
    budget_amounts: GardenBudgetAmountOut | None = Field(default=None, alias="budgetAmounts")
    score_breakdown: dict | None = Field(default=None, alias="scoreBreakdown")
    pair_warnings: list = Field(default_factory=list, alias="pairWarnings")
    layout: dict | None = None


class GardenPlanGenerateIn(BaseModel):
    budget: int
    level: int

    @field_validator("budget")
    @classmethod
    def _validate_budget(cls, v: int) -> int:
        if not 500 <= v <= 5000:
            raise ValueError("预算需在 500～5000 之间")
        return v

    @field_validator("level")
    @classmethod
    def _validate_level(cls, v: int) -> int:
        if not 1 <= v <= 5:
            raise ValueError("景观层次需在 1～5 之间")
        return v


class GardenPlanGenerateOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    batch_id: str = Field(alias="batchId")
    budget: int
    level: int
    generated_at: datetime = Field(alias="generatedAt")
    reused: bool
    plans: list[GardenPlanOut]


class GardenPlanSummaryOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    scheme_id: int = Field(alias="schemeId")
    batch_id: str = Field(alias="batchId")
    tier: str
    name: str
    price: int
    budget_limit: int | None = Field(default=None, alias="budgetLimit")
    level: int
    landscape: float
    difficulty: str
    pet_safe: bool = Field(alias="petSafe")
    created_at: datetime = Field(alias="createdAt")


class PlantCostOut(BaseModel):
    species_id: int
    common_name: str
    plant_category: str | None = None
    seedling_price: float | None = None
    pot_price: float | None = None
    soil_price: float | None = None
    install_price: float | None = None
    currency: str | None = None
    updated_at: datetime | None = None


class PlantCostIn(BaseModel):
    seedling_price: Decimal
    pot_price: Decimal
    soil_price: Decimal
    install_price: Decimal


class PlantPairRuleOut(BaseModel):
    id: int
    species_a_id: int
    species_a_name: str
    species_b_id: int
    species_b_name: str
    relation: str
    reason: str
    score_delta: int
    updated_at: datetime | None = None


class PlantPairRuleIn(BaseModel):
    species_a_id: int
    species_b_id: int
    relation: str
    reason: str = Field(max_length=255)
    score_delta: int | None = None


class PlantPairRuleUpdateIn(BaseModel):
    relation: str | None = None
    reason: str | None = Field(default=None, max_length=255)
    score_delta: int | None = None


class GardenPlanApplyOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    scheme_id: int = Field(alias="schemeId")
    applied: bool
    applied_at: datetime | None = Field(default=None, alias="appliedAt")
    total_count: int = Field(alias="totalCount")
    existing_count: int = Field(alias="existingCount")
    added_count: int = Field(alias="addedCount")
    planted_count: int = Field(alias="plantedCount")
    task_count: int = Field(alias="taskCount")
    plant_ids: list[int] = Field(default_factory=list, alias="plantIds")


class GardenPlanApplyStatusOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    scheme_id: int = Field(alias="schemeId")
    applied: bool
    applied_at: datetime | None = Field(default=None, alias="appliedAt")
    total_count: int = Field(alias="totalCount")
    planted_count: int = Field(alias="plantedCount")
    missing_count: int = Field(alias="missingCount")
    task_count: int = Field(alias="taskCount")


class GrowthRecordOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    id: int
    record_date: date = Field(alias="date")
    photo_url: str | None = Field(default=None, alias="photo")
    height_cm: float | None = Field(default=None, alias="height")
    note: str | None = None
    stage: str = ""
    stage_label: str = Field(default="", alias="stageLabel")
    created_at: datetime = Field(alias="createdAt")


class GrowthRecordIn(BaseModel):
    record_date: date | None = None
    photo_url: str | None = None
    height_cm: float | None = None
    note: str | None = None


class GrowthRecordUpdateIn(BaseModel):
    record_date: date
    height_cm: float | None = None
    note: str | None = None


class GrowthPhotoOut(BaseModel):
    url: str


class CareStatsPlantOut(BaseModel):
    user_plant_id: int
    nickname: str
    image_key: str = "plant-default"
    due: int
    completed: int
    rate: float


class CareStatsTypeOut(BaseModel):
    due: int
    completed: int


class CareStageCountOut(BaseModel):
    stage: str
    label: str
    count: int


class CareStatsOut(BaseModel):
    window_days: int
    due_count: int
    completed_count: int
    skipped_count: int
    completion_rate: float
    streak_days: int
    open_overdue_count: int
    by_plant: list[CareStatsPlantOut]
    by_care_type: dict[str, CareStatsTypeOut]
    stage_summary: list[CareStageCountOut]


class NextTaskOut(BaseModel):
    task_id: int
    user_plant_id: int
    nickname: str
    care_type: str
    scheduled_at: datetime
    days_until: int
    note: str | None = None


class TaskAdjustmentOut(BaseModel):
    id: int
    task_id: int
    user_plant_id: int
    nickname: str
    care_type: str
    factor_type: str
    reason: str
    before_at: datetime
    after_at: datetime
    created_at: datetime
    reverted_at: datetime | None = None


class RecognitionImageOut(BaseModel):
    job_id: int
    image_url: str
    status: str = "pending"


class RecognitionJobOut(BaseModel):
    job_id: int
    status: str
    image_url: str
    diagnosis_id: int | None = None
    created_at: datetime


class DiagnosisIn(BaseModel):
    recognition_job_id: int
    user_plant_id: int | None = None
    note: str | None = Field(default=None, max_length=200)


class DiagnosisCandidateOut(BaseModel):
    name: str
    confidence: float
    severity: str
    reason: str


class DiagnosisOut(BaseModel):
    diagnosis_id: int | None = None
    recognition_job_id: int
    status: str
    message: str = ""
    symptoms: list[str] = []
    candidates: list[DiagnosisCandidateOut] = []
    care_advice: str = ""
    confidence: float | None = None
    severity: str | None = None
    need_review: bool = False
    review_status: str | None = None
    created_at: datetime | None = None


class DiagnosisFollowupOut(BaseModel):
    task_id: int
    scheduled_at: datetime
    care_type: str = "checkup"
    created: bool = True


class DiagnosisReviewIn(BaseModel):
    review_status: Literal["approved", "rejected"]
    review_note: str | None = Field(default=None, max_length=200)
