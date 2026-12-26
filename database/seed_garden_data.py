#!/usr/bin/env python3
"""幂等种子：花园建设成本目录 + 植物搭配规则库（用项目 venv 运行）。

- 自加项目根到 sys.path、读 .env 的 DATABASE_URL；不 TRUNCATE/DELETE、不改表结构。
- 成本：全部 97 个物种（含 5 条 draft）用 default_cost_for 现算；已存在记录一律跳过。
- 规则：仅 status='published' 物种；冲突(自动) × 互补(自动) × 手工精选，无序对已存在即跳过。
"""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.core.database import SessionLocal  # noqa: E402
from backend.app.models import PlantCostCatalog, PlantPairRule, PlantSpecies  # noqa: E402
from backend.app.services.garden_data import DEFAULT_SCORE_DELTA, default_cost_for, normalize_pair  # noqa: E402
from sqlalchemy import select  # noqa: E402

# 手工精选 14 条：complementary 2 + compatible 12
_MANUAL_RULES = [
    ("散尾葵", "袖珍椰子", "complementary", "高低错落，同为棕榈好打理"),
    ("龟背竹", "绿萝", "complementary", "藤本共攀，垂吊成景"),
    ("袖珍椰子", "棕竹", "compatible", "水光需求接近，可同批养护"),
    ("橡皮树", "千年木", "compatible", "水光需求接近，可同批养护"),
    ("白掌", "彩叶芋", "compatible", "水光需求接近，可同批养护"),
    ("红掌", "秋海棠", "compatible", "水光需求接近，可同批养护"),
    ("蝴蝶兰", "月季", "compatible", "水光需求接近，可同批养护"),
    ("茉莉", "石竹", "compatible", "水光需求接近，可同批养护"),
    ("绿萝", "富贵竹", "compatible", "水光需求接近，可同批养护"),
    ("吊兰", "八角金盘", "compatible", "水光需求接近，可同批养护"),
    ("常春藤", "文竹", "compatible", "水光需求接近，可同批养护"),
    ("豆瓣绿", "一叶兰", "compatible", "水光需求接近，可同批养护"),
    ("天竺葵", "长春花", "compatible", "水光需求接近，可同批养护"),
    ("冷水花", "留兰香", "compatible", "水光需求接近，可同批养护"),
]


def main():
    db = SessionLocal()
    try:
        all_species = list(db.scalars(select(PlantSpecies).order_by(PlantSpecies.id)).all())

        # 1) 成本：全部 97 物种
        existing_costs = set(db.scalars(select(PlantCostCatalog.species_id)).all())
        cost_added = 0
        cost_skipped = 0
        for s in all_species:
            if s.id in existing_costs:
                cost_skipped += 1
                continue
            c = default_cost_for(s)
            db.add(PlantCostCatalog(species_id=s.id, seedling_price=c["seedling_price"], pot_price=c["pot_price"],
                                    soil_price=c["soil_price"], install_price=c["install_price"], currency="CNY"))
            cost_added += 1
        db.flush()

        # 2) 搭配规则：仅 published
        published = [s for s in all_species if s.status == "published"]
        name_to_id = {s.common_name: s.id for s in published}
        existing_pairs = {(r.species_a_id, r.species_b_id) for r in db.scalars(select(PlantPairRule)).all()}
        rule_added = 0
        rule_skipped = 0

        def add_rule(a: int, b: int, relation: str, reason: str, score: int) -> None:
            nonlocal rule_added, rule_skipped
            x, y = normalize_pair(a, b)
            if (x, y) in existing_pairs:
                rule_skipped += 1
                return
            db.add(PlantPairRule(species_a_id=x, species_b_id=y, relation=relation, reason=reason, score_delta=score))
            existing_pairs.add((x, y))
            rule_added += 1

        # ① 冲突：含 humid_loving × succulent 分类
        humid = [s for s in published if "humid_loving" in (s.plant_tags or [])]
        succ = [s for s in published if s.plant_category == "succulent"]
        for h in humid:
            for su in succ:
                add_rule(h.id, su.id, "conflict", "浇水需求冲突：喜湿植物与耐旱多肉难以同频浇水", DEFAULT_SCORE_DELTA["conflict"])

        # ② 互补：tree/palm × fern
        trees = [s for s in published if s.growth_form in ("tree", "palm")]
        ferns = [s for s in published if s.plant_category == "fern"]
        for t in trees:
            for f in ferns:
                add_rule(t.id, f.id, "complementary", "层次互补：上层乔木/棕榈形成遮蔽，下层蕨类耐阴喜湿", DEFAULT_SCORE_DELTA["complementary"])

        # ③ 手工精选 14 条
        for na, nb, rel, reason in _MANUAL_RULES:
            if na not in name_to_id:
                raise SystemExit(f"物种不存在：{na}")
            if nb not in name_to_id:
                raise SystemExit(f"物种不存在：{nb}")
            add_rule(name_to_id[na], name_to_id[nb], rel, reason, DEFAULT_SCORE_DELTA[rel])

        db.commit()
        print(f"成本 新增 {cost_added} / 跳过 {cost_skipped}")
        print(f"规则 新增 {rule_added} / 跳过 {rule_skipped}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
