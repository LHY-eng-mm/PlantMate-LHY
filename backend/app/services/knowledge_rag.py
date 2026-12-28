"""RAG 知识切片与检索层（创新点 3 / E1）。

纯 Python + SQLAlchemy，无外部服务，无 jieba/向量库。
负责：
- 把植物图鉴/养护卡/FAQ/安全规则切成可检索的知识块；
- 用确定性字符 2-gram 重叠打分，返回最相关的知识切片；
- 拼装给大模型的参考知识块。

检索失败（无表/查询异常）时抛给调用方，由 api 捕获降级。
"""
from __future__ import annotations

import re
from typing import Any

from sqlalchemy import select

from backend.app.core.database import SessionLocal
from backend.app.models import KnowledgeChunk, PlantSpecies

# 中文映射常量
LIGHT_ZH = {
    "low_to_bright_indirect": "耐低光至明亮散射光",
    "medium_indirect": "中等散射光",
    "medium_to_bright_indirect": "中等到明亮散射光",
    "bright_indirect": "明亮散射光",
    "low_to_medium_indirect": "低到中等散射光",
    "bright_indirect_to_sun": "明亮散射光到直射光",
    "bright_light": "明亮光线",
    "bright_light_to_sun": "明亮光线到直射光",
}
DIFFICULTY_ZH = {"easy": "容易", "medium": "中等", "hard": "较难"}
WIND_ZH = {"weak": "弱", "medium": "中等", "strong": "强"}
SAFETY_LEVEL_ZH = {
    "safe": "宠物与儿童相对安全",
    "caution": "需注意汁液/误食刺激",
    "restricted": "受限物种（有毒/高风险）",
}

_SAFETY_RULES = [
    ("宠物与儿童安全", "部分植物对宠物或幼儿有毒。家中饲养宠物或幼儿时，优先选择宠物安全植物；若不慎误食，请立即就医并携带植物样本。"),
    ("受限物种说明", "夹竹桃、曼陀罗、铃兰等属于受限物种（有毒/高风险），不建议家庭种植，也不进入推荐池；已有此类植物请远离儿童与宠物。"),
    ("高层与强风摆放", "高层阳台风力较强，建议把花盆放在有遮挡处或移入室内，避免高处花盆坠落造成安全风险。"),
    ("开放护栏与承重", "开放护栏上摆放盆栽时注意估重，较大盆栽建议放在地面或承重可靠处，避免超重或倾覆。"),
    ("汁液接触处理", "修剪或接触汁液可能刺激的部分植物后建议洗手，避免汁液接触眼睛；有伤口时戴手套操作。"),
]

_MAX_CONTENT = 300
_CHUNK_TYPE_ORDER = {"species": 0, "care_card": 1, "faq": 2, "safety": 3}


def _clip(text: str, limit: int = _MAX_CONTENT) -> str:
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    return text[:limit] + "…"


def _dash(v: Any) -> str:
    return "-" if v in (None, "") else str(v)


def _tags_text(sp) -> str:
    tags = getattr(sp, "plant_tags", None)
    if not tags:
        return "无"
    if isinstance(tags, list):
        return "、".join(str(x) for x in tags) or "无"
    return str(tags)


def chunk_species(sp) -> dict:
    """植物图鉴切片（draft/restricted 物种不调用）。"""
    light = LIGHT_ZH.get(getattr(sp, "light_level", ""), str(getattr(sp, "light_level", "") or "-"))
    difficulty = DIFFICULTY_ZH.get(getattr(sp, "difficulty", ""), str(getattr(sp, "difficulty", "") or "-"))
    wind = WIND_ZH.get(getattr(sp, "wind_resistance", ""), str(getattr(sp, "wind_resistance", "") or "中等"))
    safety = SAFETY_LEVEL_ZH.get(getattr(sp, "safety_level", ""), str(getattr(sp, "safety_level", "") or "-"))
    content = (
        f"学名：{sp.scientific_name}；科属：{_dash(sp.family_name)}；难度：{difficulty}；"
        f"光照：{light}；浇水间隔：{sp.water_interval_min_days}–{sp.water_interval_max_days} 天；"
        f"适温：{sp.temperature_min}–{sp.temperature_max}℃；成株高度：{_dash(sp.mature_height_cm)}cm；"
        f"抗风：{wind}；建议朝向：{_dash(sp.suitable_orientation)}；最高楼层：{_dash(sp.max_floor_level)}；"
        f"安全等级：{safety}；宠物安全：{'是' if sp.pet_safe else '否'}；毒性说明：{_dash(sp.toxicity_note)}；"
        f"养护摘要：{_dash(sp.care_summary)}；标签：{_tags_text(sp)}；分类：{_dash(sp.plant_category)}。"
    )
    return {
        "title": sp.common_name,
        "content": _clip(content),
        "chunk_type": "species",
        "species_id": sp.id,
        "source_label": f"植物图鉴·{sp.common_name}",
        "source_url": sp.source_url,
    }


def chunk_care_card(sp, card) -> dict:
    """养护卡切片（draft/restricted 物种不调用）。"""
    content = (
        f"光照：{_dash(card.light_care)}；浇水：{_dash(card.water_care)}；"
        f"温度：{_dash(card.temperature_care)}；施肥：{_dash(card.fertilizer_care)}；"
        f"修剪：{_dash(card.pruning_care)}；小贴士：{_dash(card.tip)}。"
    )
    return {
        "title": f"{sp.common_name}·养护要点",
        "content": _clip(content),
        "chunk_type": "care_card",
        "species_id": sp.id,
        "source_label": f"养护卡·{sp.common_name}",
        "source_url": None,
    }


def chunk_faq(entry) -> dict:
    """FAQ 切片。"""
    return {
        "title": entry.title,
        "content": entry.answer,
        "chunk_type": "faq",
        "species_id": None,
        "source_label": "常见养护问答库",
        "source_url": None,
    }


def chunk_safety_rules() -> list[dict]:
    """通用安全规则切片。"""
    return [
        {
            "title": title,
            "content": body,
            "chunk_type": "safety",
            "species_id": None,
            "source_label": "种植安全规则",
            "source_url": None,
        }
        for title, body in _SAFETY_RULES
    ]


def chunk_restricted_species(sp) -> dict:
    """受限物种安全提示切片（仅 safety 一条，不给养护建议）。"""
    content = (
        f"学名：{sp.scientific_name}；毒性说明：{_dash(sp.toxicity_note)}。"
        f"受限物种（有毒/高风险），不建议家庭种植，不进入推荐池。"
    )
    return {
        "title": f"{sp.common_name}·安全提示",
        "content": _clip(content),
        "chunk_type": "safety",
        "species_id": sp.id,
        "source_label": "受限物种安全提示",
        "source_url": sp.source_url,
    }


def _normalize(text: str) -> str:
    return re.sub(r"[\s\W_]+", "", (text or "").lower())


def _bigrams(text: str) -> set[str]:
    t = _normalize(text)
    if not t:
        return set()
    if len(t) == 1:
        return {t}
    return {t[i:i + 2] for i in range(len(t) - 1)}


def retrieve(question: str, plant_context: dict | None = None, top_n: int = 4, db: Session | None = None) -> list[dict]:
    """按字符 2-gram 重叠确定性检索知识切片。

    检索失败（无表/查询异常）抛给调用方，由 api 捕获降级为 hits=[]。
    返回 [{"title","snippet","score","chunk_type","source_label","species_id","content"}]，
    snippet 供来源卡展示（≤60 字），content 为完整切片正文，供参考知识注入。
    score 为 0–100 整数，按 score 降序、chunk_type 顺序、id 升序，最多 top_n（上限 6）。
    """
    top_n = max(1, min(int(top_n), 6))
    plant_context = plant_context or {}
    species_ids = set(plant_context.get("species_ids") or [])
    own_db = db is None
    if own_db:
        db = SessionLocal()
    try:
        rows = db.scalars(select(KnowledgeChunk).order_by(KnowledgeChunk.id)).all()
        q_bigrams = _bigrams(question)
        if not q_bigrams:
            return []
        species_names: dict[int, str] = {}
        species_needed = {c.species_id for c in rows if c.species_id}
        if species_needed:
            species_names = {s.id: s.common_name for s in db.scalars(
                select(PlantSpecies).where(PlantSpecies.id.in_(species_needed))
            ).all()}
        scored: list[tuple[int, str, int, dict]] = []
        for chunk in rows:
            t_bigrams = _bigrams(chunk.title) | _bigrams(chunk.content)
            if not t_bigrams:
                continue
            overlap = len(q_bigrams & t_bigrams)
            common_name = species_names.get(chunk.species_id) if chunk.species_id else None
            species_name_hit = bool(common_name and common_name in question)
            plant_boost = bool(chunk.species_id in species_ids) and overlap > 0
            if overlap < 2 and not species_name_hit:
                continue
            base = 100 * overlap / max(1, len(q_bigrams))
            score = min(100, round(base + (15 if species_name_hit else 0) + (10 if plant_boost else 0)))
            order = _CHUNK_TYPE_ORDER.get(chunk.chunk_type, 9)
            scored.append((int(score), order, chunk.id, {
                "title": chunk.title,
                "snippet": _clip(chunk.content, 60),
                "score": int(score),
                "chunk_type": chunk.chunk_type,
                "source_label": chunk.source_label,
                "species_id": chunk.species_id,
                "content": chunk.content,
            }))
        scored.sort(key=lambda x: (-x[0], x[1], x[2]))
        return [item[3] for item in scored[:top_n]]
    finally:
        if own_db:
            db.close()


def format_reference_block(hits: list[dict]) -> str:
    """把命中拼成给大模型的参考知识块。"""
    if not hits:
        return ""
    lines = ["参考知识（回答必须标注来源标题；只能依据其中信息，不得编造未给出的内容）："]
    for i, h in enumerate(hits, 1):
        body = h.get("content") or h.get("snippet", "")
        lines.append(f"[{i}] {h['title']}（来源：{h['source_label']}）：{body}")
    return "\n".join(lines)
