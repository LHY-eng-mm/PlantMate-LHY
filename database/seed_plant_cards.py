#!/usr/bin/env python3
"""database/seed_plant_cards.py —— CSV 驱动的推荐卡片幂等导入脚本。

用项目 venv 的 python 运行：
    python database/seed_plant_cards.py --dry-run
    python database/seed_plant_cards.py
    python database/seed_plant_cards.py --sync-existing

设计约定：
- 以 `common_name` 反查 `plant_species` 得到 `species_id`，再以 `species_id` 为主键幂等 upsert。
- 已存在卡片（species_id 命中）默认跳过，绝不覆盖既有 30 张卡片的任何字段；
  仅当显式传入 `--sync-existing` 时才用 CSV 内容更新已存在卡片。
- 校验：CSV 读 utf-8-sig；表头严格匹配；theme_code 限 {forest,sunshine,ocean,peach,lavender}；
  recommendation_stars 为 1–5 整数；image_key 满足 `^plant-\\d{2}$` 且对应 jpg 存在于
  miniprogram/assets/plants/ 下（否则拒绝该行）。
- 全程无 DELETE/TRUNCATE，不改表结构，不改 plant_species.status（restricted 植物保持 draft
  由 seed_plant_catalog.py 负责）。
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import func, select  # noqa: E402
from backend.app.core.database import SessionLocal  # noqa: E402
from backend.app.models import PlantRecommendationCard, PlantSpecies  # noqa: E402

CSV_PATH = Path(__file__).resolve().parent / "plant_card_catalog.csv"
PLANTS_DIR = PROJECT_ROOT / "miniprogram" / "assets" / "plants"

THEME_CODES = {"forest", "sunshine", "ocean", "peach", "lavender"}
IMAGE_KEY_RE = re.compile(r"^plant-\d{2}$")

HEADER = [
    "common_name", "image_key", "subtitle", "badge", "intro", "theme_code",
    "recommendation_stars", "light_care", "water_care", "temperature_care",
    "fertilizer_care", "pruning_care", "tip",
]

# 与植物卡片文案约束一致：subtitle ≤12，intro 与各 care 30–60 字符
_TEXT_30_60 = ("intro", "light_care", "water_care", "temperature_care",
               "fertilizer_care", "pruning_care")


def _validate(row: dict[str, str], line: int) -> list[str]:
    """校验一行卡片，返回错误原因列表（空列表=通过）。"""
    errors: list[str] = []

    theme = row.get("theme_code", "").strip()
    if theme not in THEME_CODES:
        errors.append(f"theme_code 非法：{theme!r}")

    stars_raw = row.get("recommendation_stars", "").strip()
    try:
        stars = int(stars_raw)
        if not 1 <= stars <= 5:
            errors.append(f"recommendation_stars 越界：{stars_raw!r}")
    except ValueError:
        errors.append(f"recommendation_stars 非整数：{stars_raw!r}")

    image_key = row.get("image_key", "").strip()
    if not IMAGE_KEY_RE.fullmatch(image_key):
        errors.append(f"image_key 非法（需 ^plant-\\d{{2}}$）：{image_key!r}")
    elif not (PLANTS_DIR / f"{image_key}.jpg").is_file():
        errors.append(f"image_key 对应图片不存在：{image_key}.jpg")

    if len(row.get("subtitle", "").strip()) > 12:
        errors.append(f"subtitle 超过 12 字：{len(row['subtitle'].strip())} 字")
    for f in _TEXT_30_60:
        value = row.get(f, "").strip()
        if not value:
            errors.append(f"{f} 为空")
        elif not 30 <= len(value) <= 60:
            errors.append(f"{f} 长度需 30–60 字，实际 {len(value)}")

    return errors


def _build_values(row: dict[str, str]) -> dict:
    """把 CSV 一行转成 PlantRecommendationCard 构造参数（species_id 除外）。"""
    return {
        "subtitle": row["subtitle"].strip(),
        "badge": row["badge"].strip(),
        "intro": row["intro"].strip(),
        "light_care": row["light_care"].strip(),
        "water_care": row["water_care"].strip(),
        "temperature_care": row["temperature_care"].strip(),
        "fertilizer_care": row["fertilizer_care"].strip(),
        "pruning_care": row["pruning_care"].strip(),
        "tip": row["tip"].strip(),
        "image_key": row["image_key"].strip(),
        "theme_code": row["theme_code"].strip(),
        "recommendation_stars": int(row["recommendation_stars"].strip()),
    }


def _read_rows() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    with CSV_PATH.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None or reader.fieldnames != HEADER:
            raise SystemExit(f"CSV 表头不匹配：{reader.fieldnames}")
        for row in reader:
            if not any(v.strip() for v in row.values()):
                continue
            row["_line"] = str(reader.line_num)
            rows.append(row)
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description="CSV 驱动的推荐卡片幂等导入")
    parser.add_argument("--dry-run", action="store_true", help="只打印统计，不写库")
    parser.add_argument("--sync-existing", action="store_true",
                        help="对已存在卡片按 CSV 内容更新（默认跳过，绝不覆盖）")
    args = parser.parse_args()

    rows = _read_rows()

    db = SessionLocal()
    try:
        # common_name -> species_id 映射；重复 common_name 取第一个
        name_to_id: dict[str, int] = {}
        for sid, name in db.execute(select(PlantSpecies.id, PlantSpecies.common_name)).all():
            name_to_id.setdefault(name.strip(), int(sid))

        existing_ids = set(db.scalars(select(PlantRecommendationCard.species_id)).all())

        new = 0
        updated = 0
        skipped = 0
        failed = 0
        failed_lines: list[tuple[str, str, str]] = []

        for row in rows:
            line = row["_line"]
            name = row["common_name"].strip()

            errors = _validate(row, int(line) if line.isdigit() else -1)
            if errors:
                failed += 1
                failed_lines.append((line, name, "；".join(errors)))
                continue

            species_id = name_to_id.get(name)
            if species_id is None:
                failed += 1
                failed_lines.append((line, name, "plant_species 中找不到该 common_name"))
                continue

            exists = species_id in existing_ids
            if exists and not args.sync_existing:
                skipped += 1
                continue

            values = _build_values(row)
            if args.dry_run:
                new += 1 if not exists else 0
                updated += 1 if exists else 0
                continue

            if exists:
                card = db.get(PlantRecommendationCard, species_id)
                for k, v in values.items():
                    setattr(card, k, v)
                updated += 1
            else:
                db.add(PlantRecommendationCard(species_id=species_id, **values))
                existing_ids.add(species_id)
                new += 1

        if not args.dry_run:
            db.commit()

        print(f"{'[DRY-RUN] ' if args.dry_run else ''}卡片导入：CSV 共 {len(rows)} 条\n")
        print(f"  新增 {new} / 更新 {updated} / 跳过 {skipped} / 失败 {failed}")

        if failed_lines:
            print(f"\n失败明细（{len(failed_lines)} 条）：")
            for line, name, reason in failed_lines:
                print(f"  第 {line} 行 | {name} | {reason}")

        if not args.dry_run:
            total = db.scalar(select(func.count()).select_from(PlantRecommendationCard))
            published = db.scalar(
                select(func.count())
                .select_from(PlantRecommendationCard)
                .join(PlantSpecies, PlantSpecies.id == PlantRecommendationCard.species_id)
                .where(PlantSpecies.status == "published")
            )
            draft = db.scalar(
                select(func.count())
                .select_from(PlantRecommendationCard)
                .join(PlantSpecies, PlantSpecies.id == PlantRecommendationCard.species_id)
                .where(PlantSpecies.status == "draft")
            )
            print(f"\n库内校验：plant_recommendation_cards 总数 {total}"
                  f"（published {published} + draft {draft}）")

        if failed:
            print("\n存在失败记录，退出码 1。")
            return 1
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
