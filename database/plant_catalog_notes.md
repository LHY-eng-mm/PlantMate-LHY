# 植物目录口径说明（plant_catalog.csv）

本文件是「幂等导入」的唯一权威数据源，供后续 seed 脚本读取。共 24 列，其中前 16 列与
`plant_species` 主表字段一一对应（不含 `status`，`status` 由导入时按 `batch` 与
`safety_level` 决定）。`plant_tags` 在 CSV 中用英文分号 `;` 分隔，导入时转为 JSON 数组。

| # | 列名 | 类型 | 取值 / 口径 | 来源 |
|---|------|------|-------------|------|
| 1 | common_name | 文本 | 中文通用名，全局唯一 | 中国植物志 / 园艺市场通用名 |
| 2 | scientific_name | 文本 | 拉丁学名（双名法），全局唯一 | POWO（Plants of the World Online）优先，保留园艺通用异名 |
| 3 | family_name | 文本 | 拉丁科名，不得留空 | POWO；供 `_HUMID_LOVING_FAMILIES` 与喜湿判断 |
| 4 | difficulty | 枚举 | `easy` / `medium` / `hard` | 综合光照/湿度/病虫害敏感度 |
| 5 | light_level | 枚举 | `_LIGHT_RANGES` 的 8 个键之一，不得自创 | 见下方「光照枚举」 |
| 6–7 | water_interval_min/max_days | 整数 | 1–90，且 min ≤ max | 常见园艺资料（浇水频率） |
| 8–9 | temperature_min/max | 整数 | min < max，单位 ℃ | 主流园艺资料（耐寒/耐热） |
| 10 | pet_safe | 布尔 | `true` / `false` | ASPCA 等权威口径；仅明确对猫狗无害才 `true` |
| 11 | toxicity_note | 文本 | 毒性/风险说明 | ASPCA / 中国植物志 |
| 12 | care_summary | 文本 | 一句话养护要点 | 常见园艺资料 |
| 13 | source_url | 文本 | 参考资料 URL，可空 | POWO 等 |
| 14 | wind_resistance | 枚举 | `weak` / `medium` / `strong` | 见「属性估算规则」 |
| 15 | growth_form | 枚举 | `herb` / `shrub` / `tree` / `vine` / `succulent` | 株型 |
| 16 | mature_height_cm | 整数 | 室内成熟株高（cm），≥0 | 园艺资料 |
| 17 | root_type | 枚举 | `shallow` / `medium` / `deep` | 根系形态 |
| 18 | container_weight_kg | 整数 | 含盆土估重（kg），≥0 | 见「属性估算规则」 |
| 19 | safety_level | 枚举 | `safe` / `caution` / `restricted` | 见「属性估算规则」；`restricted` 仅给有毒/高风险对照物种 |
| 20 | suitable_orientation | 枚举列表 | `east/south/west/north` 英文逗号分隔，至少 1 个 | 按喜光/耐阴方向 |
| 21 | max_floor_level | 整数 | 1–5（1=低层弱风，5=高层强风均可） | 见「属性估算规则」 |
| 22 | plant_category | 枚举 | `foliage` / `flowering` / `succulent` / `fern` / `palm` / `vine` / `woody` | 首要用途/类型 |
| 23 | plant_tags | 枚举列表 | 分号分隔，取值限于 `succulent;flowering;foliage;fern;palm;vine;woody;drought_tolerant;humid_loving;fragrant;toxic`，可多值/可空 | 标签驱动评分 |
| 24 | batch | 枚举 | `batch1`(现有保留 30) / `batch2`(观叶) / `batch3`(观花) / `batch4`(多肉耐旱) / `batch5`(棕榈/藤本/木本/香草) | 导入批次 |

## 光照枚举（light_level，严格对应 `_LIGHT_RANGES` 键）

`low_to_bright_indirect`、`low_to_medium_indirect`、`medium_indirect`、
`medium_to_bright_indirect`、`bright_indirect`、`bright_indirect_to_sun`、
`bright_light`、`bright_light_to_sun`。不得自创其它取值。

## 属性估算规则

1. **含盆土估重（container_weight_kg）** = 盆器自重 + 基质体积估算。
   基质湿重按约 1 L ≈ 1 kg 估算，典型口径：
   - 小型草本/多肉（≤40 cm，1–3 L 基质）→ 1–5 kg；
   - 中型草本/灌木（40–100 cm，5–10 L）→ 5–12 kg；
   - 大型灌木/小乔木（1–2 m，10–20 L）→ 10–25 kg；
   - 大乔木/高棕榈（>2 m，20–40 L 以上）→ 25–45 kg。
   盆器（陶/塑）另计 1–3 kg。

2. **抗风等级（wind_resistance）**：按株高、株幅与茎干木质化程度分档。
   - `weak`：茎软、叶大的草本/藤本（如白掌、绿萝、蕨类、竹芋）；
   - `medium`：半木质化灌木、中小型木本（如富贵竹、八角金盘）；
   - `strong`：木质主干明显的大乔木，或株型紧凑、茎粗硬的仙人掌/多肉（如橡皮树、龙舌兰、金琥）。

3. **max_floor_level**：按抗风等级与株型综合给值（1–5，5=高层强风环境也可承受）。
   - 高大/重盆、抗风弱的乔木棕榈（如琴叶榕、散尾葵、鱼尾葵）→ 3；
   - 中型灌木（如月季、茉莉、八角金盘）→ 4；
   - 矮小草本、紧凑多肉、垂吊藤本 → 5；
   - 强抗风且株型紧凑（如金琥、芦荟、龙舌兰）→ 5（高层仍安全）。

4. **安全等级（safety_level）**：按毒性强弱 + 物理风险（刺、汁液）判定。
   - `safe`：无毒、无刺、汁液无刺激（多为 ASPCA 明确无毒，如椒草、蕨类、多数多肉）；
   - `caution`：轻微毒性、汁液刺激或带皮刺（如天南星科、龙血树、月季）；
   - `restricted`：全株/汁液强毒或显著物理伤害的对照物种（如沙漠玫瑰、龙舌兰）。

## 其他约定

- **pet_safe=true 仅限 ASPCA 等权威口径明确对猫狗无害的物种**；缺权威数据的一律
  按谨慎原则标 `false` 并在 toxicity_note 说明「缺少权威数据」。
- **`restricted` 只给有毒/高风险对照物种**，作为后续 seed 的安全护栏（导入后
  `status='draft'`、不进公共推荐）。
- `batch1` 为现有 30 种植物的字段原值保留，导入时以 `scientific_name` 幂等匹配，
  不得覆盖既有字段值。
- 学名拿不准的物种**宁可不收**，避免编造；本目录物种均为花市/电商常见、适合家庭
  室内或阳台种植的真实物种。
- **plant_tags 不写入 `foliage`**：`foliage` 仅由 `plant_category` 表达，标签里不使用
  `foliage`（校验脚本的合法标签集合保留 `foliage` 用于向后兼容，目录数据不填它）。
- **中文名用花市常用名时，必须与学名对应的物种一致**，避免「鹅掌柴/鹅掌藤」
  「玉蝶/月影」等混称。例：`Schefflera arboricola` 对应「鹅掌藤」（「鹅掌柴」为
  `Schefflera octophylla`），`Echeveria secunda var. glauca` 对应「玉蝶」。
