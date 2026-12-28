"""构建 RAG 知识切片（创新点 3 / E1）。

读取 plant_species、plant_recommendation_cards 与 _CARE_FAQ，
按 (title, chunk_type) upsert 到 knowledge_chunks，可重复运行且行数稳定。
"""
import sys
from pathlib import Path
from datetime import datetime

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import select

from backend.app.core.database import SessionLocal
from backend.app.models import KnowledgeChunk, PlantSpecies, PlantRecommendationCard
from backend.app.services import knowledge_rag


def main() -> None:
    db = SessionLocal()
    try:
        species = list(db.scalars(select(PlantSpecies).order_by(PlantSpecies.id)).all())
        cards = {c.species_id: c for c in db.scalars(select(PlantRecommendationCard)).all()}
        from backend.app.api import _CARE_FAQ

        chunks: list[dict] = []
        # 通用安全规则
        chunks.extend(knowledge_rag.chunk_safety_rules())
        # FAQ
        for entry in _CARE_FAQ:
            chunks.append(knowledge_rag.chunk_faq(entry))
        # 物种
        for sp in species:
            is_restricted = getattr(sp, "safety_level", "") == "restricted" or getattr(sp, "status", "") == "draft"
            if is_restricted:
                chunks.append(knowledge_rag.chunk_restricted_species(sp))
                continue
            chunks.append(knowledge_rag.chunk_species(sp))
            card = cards.get(sp.id)
            if card:
                chunks.append(knowledge_rag.chunk_care_card(sp, card))

        existing = { (c.title, c.chunk_type): c for c in db.scalars(select(KnowledgeChunk)).all() }
        now = datetime.now()
        new_count = 0
        update_count = 0
        for ch in chunks:
            key = (ch["title"], ch["chunk_type"])
            row = existing.get(key)
            if row:
                row.content = ch["content"]
                row.species_id = ch["species_id"]
                row.source_label = ch["source_label"]
                row.source_url = ch["source_url"]
                row.updated_at = now
                update_count += 1
            else:
                db.add(KnowledgeChunk(**ch))
                new_count += 1
        db.commit()

        by_type: dict[str, int] = {}
        total = 0
        for c in db.scalars(select(KnowledgeChunk)).all():
            by_type[c.chunk_type] = by_type.get(c.chunk_type, 0) + 1
            total += 1
        print(f"新增 {new_count}，更新 {update_count}，总数 {total}")
        for k in sorted(by_type):
            print(f"  {k}: {by_type[k]}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
