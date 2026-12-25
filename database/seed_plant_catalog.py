#!/usr/bin/env python3
"""database/seed_plant_catalog.py —— CSV 驱动的幂等导入脚本。

用项目 venv 的 python 运行：
    python database/seed_plant_catalog.py --dry-run --all
    python database/seed_plant_catalog.py --all
    python database/seed_plant_catalog.py --batch 2

设计约定：
- 以 `scientific_name` 为主键幂等匹配；`common_name` 做辅助唯一性校验（脚本内双键去重，
  不依赖数据库唯一索引兜底）。
- 已存在（scientific_name 命中）默认跳过，绝不覆盖任何字段；scientific_name 不存在但
  common_name 已存在 → 视为冲突失败并拒绝。
- `safety_level='restricted'` 的记录强制 `status='draft'`，其余默认 `'published'`。
- 类型转换：pet_safe "true"/"false"→bool；7 个整数列转 int；plant_tags 先按英文分号
  拆成 `list[str]` 再写 JSON 列（禁止写入 "succulent;drought_tolerant" 这类字符串，
  否则 `_plant_tags` 解析失败、多肉/开花/喜湿标签评分静默失效）。
- 全程无 TRUNCATE/DELETE，不改表结构。
"""

from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import func, select  # noqa: E402
from backend.app.core.database import SessionLocal  # noqa: E402
from backend.app.models import PlantSpecies  # noqa: E402

CSV_PATH = Path(__file__).resolve().parent / "plant_catalog.csv"

# 与 _score_plant / _validate_plant_innovation_fields 严格一致的枚举口径
LIGHT_LEVELS = {
    "low_to_bright_indirect", "low_to_medium_indirect", "medium_indirect",
    "medium_to_bright_indirect", "bright_indirect", "bright_indirect_to_sun",
    "bright_light", "bright_light_to_sun",
}
DIFFICULTIES = {"easy", "medium", "hard"}
WIND_RESISTANCE = {"weak", "medium", "strong"}
GROWTH_FORMS = {"herb", "shrub", "tree", "vine", "succulent"}
ROOT_TYPES = {"shallow", "medium", "deep"}
SAFETY_LEVELS = {"safe", "caution", "restricted"}
ORIENTATIONS = {"east", "south", "west", "north"}
PLANT_CATEGORIES = {"foliage", "flowering", "succulent", "fern", "palm", "vine", "woody"}
PLANT_TAGS = {
    "succulent", "flowering", "foliage", "fern", "palm", "vine", "woody",
    "drought_tolerant", "humid_loving", "fragrant", "toxic",
}
BATCHES = ("batch1", "batch2", "batch3", "batch4", "batch5")

_INT_FIELDS = (
    "water_interval_min_days", "water_interval_max_days", "temperature_min", "temperature_max",
    "mature_height_cm", "container_weight_kg", "max_floor_level",
)

HEADER = [
    "common_name", "scientific_name", "family_name", "difficulty", "light_level",
    "water_interval_min_days", "water_interval_max_days", "temperature_min", "temperature_max",
    "pet_safe", "toxicity_note", "care_summary", "source_url", "wind_resistance", "growth_form",
    "mature_height_cm", "root_type", "container_weight_kg", "safety_level", "suitable_orientation",
    "max_floor_level", "plant_category", "plant_tags", "batch",
]


def _to_bool(value: str) -> bool:
    return value.strip().lower() == "true"


def _to_int(value: str) -> int | None:
    try:
        return int(value.strip())
    except (TypeError, ValueError):
        return None


def _parse_tags(value: str) -> list[str]:
    """把分号分隔的标签串拆成 list[str]；空串返回空列表。"""
    return [t.strip() for t in value.split(";") if t.strip()]


def _validate(row: dict[str, str], line: int) -> list[str]:
    """校验关键字段非空且合法，返回错误原因列表（空列表=通过）。"""
    errors: list[str] = []

    def non_empty(field: str) -> str:
        return row.get(field, "").strip()

    # 枚举字段
    if non_empty("difficulty") not in DIFFICULTIES:
        errors.append(f"difficulty 非法：{row.get('difficulty')!r}")
    if non_empty("light_level") not in LIGHT_LEVELS:
        errors.append(f"light_level 非法：{row.get('light_level')!r}")
    if non_empty("wind_resistance") not in WIND_RESISTANCE:
        errors.append(f"wind_resistance 非法/为空：{row.get('wind_resistance')!r}")
    if non_empty("growth_form") not in GROWTH_FORMS:
        errors.append(f"growth_form 非法/为空：{row.get('growth_form')!r}")
    if non_empty("root_type") not in ROOT_TYPES:
        errors.append(f"root_type 非法/为空：{row.get('root_type')!r}")
    if non_empty("safety_level") not in SAFETY_LEVELS:
        errors.append(f"safety_level 非法/为空：{row.get('safety_level')!r}")
    if non_empty("plant_category") not in PLANT_CATEGORIES:
        errors.append(f"plant_category 非法/为空：{row.get('plant_category')!r}")

    # 整数列
    ints: dict[str, int] = {}
    for f in _INT_FIELDS:
        v = _to_int(row.get(f, ""))
        if v is None:
            errors.append(f"{f} 非整数：{row.get(f)!r}")
            continue
        ints[f] = v

    if "mature_height_cm" in ints and ints["mature_height_cm"] <= 0:
        errors.append(f"mature_height_cm 必须 > 0：{ints['mature_height_cm']}")
    if "container_weight_kg" in ints and ints["container_weight_kg"] <= 0:
        errors.append(f"container_weight_kg 必须 > 0：{ints['container_weight_kg']}")
    if "max_floor_level" in ints and not 1 <= ints["max_floor_level"] <= 5:
        errors.append(f"max_floor_level 必须 1–5：{ints['max_floor_level']}")
    if "water_interval_min_days" in ints and "water_interval_max_days" in ints:
        if ints["water_interval_min_days"] > ints["water_interval_max_days"]:
            errors.append("water_interval_min_days 不能大于 max_days")

    # pet_safe 布尔
    if non_empty("pet_safe") not in {"true", "false"}:
        errors.append(f"pet_safe 非法：{row.get('pet_safe')!r}")

    # 适宜朝向：至少 1 个合法值
    orient = non_empty("suitable_orientation")
    if not orient:
        errors.append("suitable_orientation 为空")
    else:
        tokens = [t.strip() for t in orient.split(",") if t.strip()]
        if not tokens or any(t not in ORIENTATIONS for t in tokens):
            errors.append(f"suitable_orientation 非法：{orient!r}")

    # 标签：允许为空（foliage 无标签），非空时必须属于合法集合
    raw_tags = non_empty("plant_tags")
    if raw_tags:
        tags = _parse_tags(raw_tags)
        bad = [t for t in tags if t not in PLANT_TAGS]
        if bad:
            errors.append(f"plant_tags 含非法标签 {bad}")

    # 必填文本
    for f in ("common_name", "scientific_name", "family_name", "care_summary"):
        if not non_empty(f):
            errors.append(f"{f} 为空")

    return errors


def _build_values(row: dict[str, str]) -> dict:
    """把 CSV 一行转成 PlantSpecies 构造参数（含类型转换）。"""
    tags = _parse_tags(row.get("plant_tags", ""))
    return {
        "common_name": row["common_name"].strip(),
        "scientific_name": row["scientific_name"].strip(),
        "family_name": row["family_name"].strip() or None,
        "difficulty": row["difficulty"].strip(),
        "light_level": row["light_level"].strip(),
        "water_interval_min_days": int(row["water_interval_min_days"].strip()),
        "water_interval_max_days": int(row["water_interval_max_days"].strip()),
        "temperature_min": int(row["temperature_min"].strip()),
        "temperature_max": int(row["temperature_max"].strip()),
        "pet_safe": _to_bool(row["pet_safe"]),
        "toxicity_note": row["toxicity_note"].strip() or None,
        "care_summary": row["care_summary"].strip(),
        "source_url": row["source_url"].strip() or None,
        "wind_resistance": row["wind_resistance"].strip(),
        "growth_form": row["growth_form"].strip(),
        "mature_height_cm": int(row["mature_height_cm"].strip()),
        "root_type": row["root_type"].strip(),
        "container_weight_kg": int(row["container_weight_kg"].strip()),
        "safety_level": row["safety_level"].strip(),
        "suitable_orientation": row["suitable_orientation"].strip(),
        "max_floor_level": int(row["max_floor_level"].strip()),
        "plant_tags": tags,  # 关键：list[str]，不是分号字符串
        "plant_category": row["plant_category"].strip(),
    }


def _read_rows() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    with CSV_PATH.open("r", encoding="utf-8-sig", newline="") as f:  # 必须 utf-8-sig，否则首列变 \ufeffcommon_name
        reader = csv.DictReader(f)
        if reader.fieldnames is None or reader.fieldnames != HEADER:
            raise SystemExit(f"CSV 表头不匹配：{reader.fieldnames}")
        for row in reader:
            line = reader.line_num
            if not any(v.strip() for v in row.values()):
                continue
            row["_line"] = str(line)
            rows.append(row)
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description="CSV 驱动的植物目录幂等导入")
    parser.add_argument("--batch", choices=["1", "2", "3", "4", "5", "all"], default=None,
                        help="导入指定批次（1–5），或 --batch all 导入全部")
    parser.add_argument("--all", action="store_true", help="导入全部批次（等价 --batch all）")
    parser.add_argument("--dry-run", action="store_true", help="只打印即将新增/跳过的条数与样例，不写库")
    args = parser.parse_args()

    if args.all or args.batch in (None, "all"):
        selected_batches = BATCHES
        batch_label = "--all"
    else:
        selected_batches = (f"batch{args.batch}",)
        batch_label = f"batch{args.batch}"
    all_rows = _read_rows()
    rows = [r for r in all_rows if r.get("batch", "").strip() in selected_batches]

    db = SessionLocal()
    try:
        existing_scientific = set(db.scalars(select(PlantSpecies.scientific_name)).all())
        existing_common = set(db.scalars(select(PlantSpecies.common_name)).all())

        # 按批次统计
        summary: dict[str, dict[str, int]] = {b: {"new": 0, "skip": 0, "fail": 0} for b in BATCHES}
        inserted_samples: list[str] = []
        failed_lines: list[tuple[str, str, str]] = []  # (line, name, reason)

        for row in rows:
            batch = row.get("batch", "").strip()
            line = row.get("_line", "?")
            name = row.get("common_name", "").strip()

            errors = _validate(row, int(line) if line.isdigit() else -1)
            if errors:
                summary[batch]["fail"] += 1
                failed_lines.append((line, name or "(无中文名)", "；".join(errors)))
                continue

            sci = row["scientific_name"].strip()
            cmn = row["common_name"].strip()

            if sci in existing_scientific:
                summary[batch]["skip"] += 1
                continue
            if cmn in existing_common:
                summary[batch]["fail"] += 1
                failed_lines.append((line, cmn, f"common_name 已存在但 scientific_name({sci}) 不同，冲突"))
                continue

            summary[batch]["new"] += 1
            if not args.dry_run:
                values = _build_values(row)
                values["status"] = "draft" if values["safety_level"] == "restricted" else "published"
                db.add(PlantSpecies(**values))
                existing_scientific.add(sci)
                existing_common.add(cmn)
            else:
                inserted_samples.append(cmn)

        if not args.dry_run:
            db.commit()

        # 汇总输出
        print(f"{'[DRY-RUN] ' if args.dry_run else ''}批次：{batch_label}  共 {len(rows)} 条（来自 CSV）\n")
        for b in BATCHES:
            s = summary[b]
            print(f"  {b}: 新增 {s['new']} / 跳过 {s['skip']} / 失败 {s['fail']}")

        if args.dry_run and inserted_samples:
            print("\n即将新增样例（前 15 条）：")
            for n in inserted_samples[:15]:
                print(f"  - {n}")

        if failed_lines:
            print(f"\n失败明细（{len(failed_lines)} 条）：")
            for line, name, reason in failed_lines:
                print(f"  第 {line} 行 | {name} | {reason}")

        # 校验总数（非 dry-run 才读库汇总）
        if not args.dry_run:
            total = db.scalar(select(func.count()).select_from(PlantSpecies))
            published = db.scalar(select(func.count()).select_from(PlantSpecies).where(PlantSpecies.status == "published"))
            draft = db.scalar(select(func.count()).select_from(PlantSpecies).where(PlantSpecies.status == "draft"))
            pet_true = db.scalar(select(func.count()).select_from(PlantSpecies).where(PlantSpecies.pet_safe == True))  # noqa: E712
            safety = dict(db.execute(
                select(PlantSpecies.safety_level, func.count()).group_by(PlantSpecies.safety_level)
            ).all())
            print(f"\n库内校验：plant_species 总数 {total}（published {published} + draft {draft}）")
            print(f"  pet_safe=true：{pet_true}")
            print(f"  safety_level 分布：{dict(sorted(safety.items()))}")

        if failed_lines:
            print("\n存在失败记录，退出码 1。")
            return 1
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
