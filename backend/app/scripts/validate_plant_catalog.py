#!/usr/bin/env python3
"""校验 database/plant_catalog.csv 的唯一权威数据源口径。

纯标准库（csv / collections / pathlib / sys），不新增任何依赖。

用法：
    python backend/app/scripts/validate_plant_catalog.py [path/to/plant_catalog.csv]

未传路径时，默认读取项目根目录下的 database/plant_catalog.csv。
校验通过打印分布统计并 exit 0；发现任何错误时逐条列出「行号 + 字段 + 原因」并 exit 1。
"""

from __future__ import annotations

import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CSV = PROJECT_ROOT / "database" / "plant_catalog.csv"

# 与 _score_plant / _validate_plant_innovation_fields 严格对齐的枚举口径。
LIGHT_LEVELS = {
    "low_to_bright_indirect",
    "low_to_medium_indirect",
    "medium_indirect",
    "medium_to_bright_indirect",
    "bright_indirect",
    "bright_indirect_to_sun",
    "bright_light",
    "bright_light_to_sun",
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
BATCHES = {"batch1", "batch2", "batch3", "batch4", "batch5"}

HEADER = [
    "common_name", "scientific_name", "family_name", "difficulty", "light_level",
    "water_interval_min_days", "water_interval_max_days", "temperature_min", "temperature_max",
    "pet_safe", "toxicity_note", "care_summary", "source_url", "wind_resistance", "growth_form",
    "mature_height_cm", "root_type", "container_weight_kg", "safety_level", "suitable_orientation",
    "max_floor_level", "plant_category", "plant_tags", "batch",
]
TOTAL_MIN, TOTAL_MAX = 80, 100

_INT_FIELDS = (
    "water_interval_min_days", "water_interval_max_days", "temperature_min", "temperature_max",
    "mature_height_cm", "container_weight_kg", "max_floor_level",
)


def _to_int(value: str, field: str) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _add_error(errors: list[tuple[int, str, str]], line: int, field: str, reason: str) -> None:
    errors.append((line, field, reason))


def validate_row(row: dict[str, str], line: int, errors: list[tuple[int, str, str]]) -> None:
    for field in ("common_name", "scientific_name", "family_name", "difficulty", "light_level",
                  "toxicity_note", "care_summary", "safety_level", "plant_category", "batch"):
        if not row.get(field, "").strip():
            _add_error(errors, line, field, "不能为空")

    if row.get("difficulty", "").strip() not in DIFFICULTIES:
        _add_error(errors, line, "difficulty", f"必须是 {sorted(DIFFICULTIES)} 之一，当前为 {row.get('difficulty')!r}")

    if row.get("light_level", "").strip() not in LIGHT_LEVELS:
        _add_error(errors, line, "light_level", f"必须是 8 个合法光照键之一，当前为 {row.get('light_level')!r}")

    if row.get("wind_resistance", "").strip() not in WIND_RESISTANCE:
        _add_error(errors, line, "wind_resistance", f"必须是 {sorted(WIND_RESISTANCE)} 之一，当前为 {row.get('wind_resistance')!r}")

    if row.get("growth_form", "").strip() not in GROWTH_FORMS:
        _add_error(errors, line, "growth_form", f"必须是 {sorted(GROWTH_FORMS)} 之一，当前为 {row.get('growth_form')!r}")

    if row.get("root_type", "").strip() not in ROOT_TYPES:
        _add_error(errors, line, "root_type", f"必须是 {sorted(ROOT_TYPES)} 之一，当前为 {row.get('root_type')!r}")

    if row.get("safety_level", "").strip() not in SAFETY_LEVELS:
        _add_error(errors, line, "safety_level", f"必须是 {sorted(SAFETY_LEVELS)} 之一，当前为 {row.get('safety_level')!r}")

    if row.get("plant_category", "").strip() not in PLANT_CATEGORIES:
        _add_error(errors, line, "plant_category", f"必须是 {sorted(PLANT_CATEGORIES)} 之一，当前为 {row.get('plant_category')!r}")

    if row.get("batch", "").strip() not in BATCHES:
        _add_error(errors, line, "batch", f"必须是 {sorted(BATCHES)} 之一，当前为 {row.get('batch')!r}")

    # 整数与范围字段
    int_values: dict[str, int] = {}
    for field in _INT_FIELDS:
        value = _to_int(row.get(field, "").strip(), field)
        if value is None:
            _add_error(errors, line, field, f"必须是整数，当前为 {row.get(field)!r}")
            continue
        int_values[field] = value

    if "water_interval_min_days" in int_values and "water_interval_max_days" in int_values:
        if not 1 <= int_values["water_interval_min_days"] <= 90 or not 1 <= int_values["water_interval_max_days"] <= 90:
            _add_error(errors, line, "water_interval_*_days", "浇水周期需在 1–90 天之间")
        elif int_values["water_interval_min_days"] > int_values["water_interval_max_days"]:
            _add_error(errors, line, "water_interval_*_days", "最短浇水周期不能大于最长周期")

    if "temperature_min" in int_values and "temperature_max" in int_values:
        if int_values["temperature_min"] >= int_values["temperature_max"]:
            _add_error(errors, line, "temperature_*", "最低温度必须严格小于最高温度")

    if "mature_height_cm" in int_values and int_values["mature_height_cm"] < 0:
        _add_error(errors, line, "mature_height_cm", "成熟株高不能为负")

    if "container_weight_kg" in int_values and int_values["container_weight_kg"] < 0:
        _add_error(errors, line, "container_weight_kg", "含盆土估重不能为负")

    if "max_floor_level" in int_values and not 1 <= int_values["max_floor_level"] <= 5:
        _add_error(errors, line, "max_floor_level", "必须是 1–5 整数，当前为 " + str(int_values["max_floor_level"]))

    # pet_safe 布尔
    if row.get("pet_safe", "").strip().lower() not in {"true", "false"}:
        _add_error(errors, line, "pet_safe", f"必须是 true/false，当前为 {row.get('pet_safe')!r}")

    # 适宜朝向：至少 1 个合法值，用英文逗号分隔
    raw_orientation = row.get("suitable_orientation", "").strip()
    if not raw_orientation:
        _add_error(errors, line, "suitable_orientation", "至少需要 1 个朝向")
    else:
        tokens = [t.strip() for t in raw_orientation.split(",") if t.strip()]
        if not tokens:
            _add_error(errors, line, "suitable_orientation", "至少需要 1 个朝向")
        else:
            bad = [t for t in tokens if t not in ORIENTATIONS]
            if bad:
                _add_error(errors, line, "suitable_orientation", f"含非法朝向 {bad}，仅支持 {sorted(ORIENTATIONS)}")

    # 标签：分号分隔，取值限于枚举，可空
    raw_tags = row.get("plant_tags", "").strip()
    if raw_tags:
        tags = [t.strip() for t in raw_tags.split(";") if t.strip()]
        bad = [t for t in tags if t not in PLANT_TAGS]
        if bad:
            _add_error(errors, line, "plant_tags", f"含非法标签 {bad}，仅支持 {sorted(PLANT_TAGS)}")


def main() -> int:
    csv_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_CSV
    if not csv_path.exists():
        print(f"找不到 CSV：{csv_path}")
        return 1

    errors: list[tuple[int, str, str]] = []
    rows: list[dict[str, str]] = []
    seen_common: dict[str, int] = {}
    seen_scientific: dict[str, int] = {}

    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        header = reader.fieldnames
        if header is None or header != HEADER:
            print(f"表头不匹配，期望 {HEADER}")
            print(f"实际 {header}")
            return 1
        for row in reader:
            line = reader.line_num
            # 跳过整行全空
            if not any(v.strip() for v in row.values()):
                continue
            rows.append(row)
            validate_row(row, line, errors)

            common = row.get("common_name", "").strip()
            scientific = row.get("scientific_name", "").strip()
            if common and common in seen_common:
                _add_error(errors, line, "common_name", f"与第 {seen_common[common]} 行重复：{common!r}")
            elif common:
                seen_common[common] = line
            if scientific and scientific in seen_scientific:
                _add_error(errors, line, "scientific_name", f"与第 {seen_scientific[scientific]} 行重复：{scientific!r}")
            elif scientific:
                seen_scientific[scientific] = line

    total = len(rows)
    if errors:
        print(f"校验失败：共 {len(errors)} 个错误。\n")
        for line, field, reason in errors:
            print(f"  第 {line} 行 | 字段 {field} | {reason}")
        print()
        return 1

    # 总数与批次分布
    batch_counter = Counter(r.get("batch", "").strip() for r in rows)
    category_counter = Counter(r.get("plant_category", "").strip() for r in rows)
    difficulty_counter = Counter(r.get("difficulty", "").strip() for r in rows)
    pet_safe_counter = Counter(r.get("pet_safe", "").strip().lower() for r in rows)
    safety_counter = Counter(r.get("safety_level", "").strip() for r in rows)

    print(f"CSV 路径：{csv_path}")
    print(f"总条数：{total}（要求 {TOTAL_MIN}–{TOTAL_MAX}）\n")

    if not TOTAL_MIN <= total <= TOTAL_MAX:
        print(f"[错误] 总数 {total} 不在 {TOTAL_MIN}–{TOTAL_MAX} 范围内。")
        return 1

    print("按 batch 分布：")
    for b in sorted(BATCHES):
        print(f"  {b}: {batch_counter.get(b, 0)}")
    print("按 plant_category 分布：")
    for c in sorted(PLANT_CATEGORIES):
        print(f"  {c}: {category_counter.get(c, 0)}")
    print("按 difficulty 分布：")
    for d in sorted(DIFFICULTIES):
        print(f"  {d}: {difficulty_counter.get(d, 0)}")
    print("按 pet_safe 分布：")
    print(f"  true: {pet_safe_counter.get('true', 0)}")
    print(f"  false: {pet_safe_counter.get('false', 0)}")
    print("按 safety_level 分布：")
    for s in sorted(SAFETY_LEVELS):
        print(f"  {s}: {safety_counter.get(s, 0)}")

    print("\n校验通过：无重复学名/中文名，枚举与范围全部合规。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
