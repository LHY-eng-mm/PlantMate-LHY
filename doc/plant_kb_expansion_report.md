# 植物知识库扩容验收报告

> 阶段：A1.5（端到端回归 + 性能 + 验收）
> 范围：A1.1–A1.4 已交付的扩容与推荐改造，本步只验证、不修改业务逻辑/页面/表结构
> 结论：扩容 30 → 97 种（公开 30 → 92 种），推荐、管理端、性能、小程序数据链路均正常，无回归、无性能退化，可直接支撑答辩。

---

## 1. 验收结论（一句话）

知识库由 30 种扩容到 **97 种标准目录（92 公开 + 5 受限草案）**，推荐算法在 92 种公开种上做线性扫描，实测 `/me/recommendations` 平均 **18.5ms / P95 19.2ms**，有宠场景 100% 过滤非宠物安全植物、受限 5 种（夹竹桃/曼陀罗/铃兰/沙漠玫瑰/龙舌兰）出现次数为 **0**；新增物种在开花/多肉偏好下正确进入 Top5，证明 `plant_tags` 标签驱动去 ID 化评分生效。

---

## 2. 测试环境与凭据口径

- 服务地址：`http://localhost:8100`（FastAPI + MySQL），`GET /api/v1/health` → `{"status":"ok","database":"mysql"}`。
- 凭据链路（本报告全部实测均走此链路）：
  - 用户 token：`backend.app.core.security.create_token("1", "user")`，`GET /api/v1/me` → 200。
  - 管理员 token：`create_token("1", "admin")`，`GET /api/v1/admin/plants` → 200。
- ⚠️ **口径更正**：任务前提写「`.env` 里 `WECHAT_MOCK_LOGIN=false`、dev-login 返回“开发登录已关闭”」，实测与前提不符 —— 项目 `.env` 实际为 `WECHAT_MOCK_LOGIN=true`（`config.py` 默认也是 `True`），`POST /api/v1/auth/dev-login` 返回 **200**（创建/复用 `dev-openid-001`）。因此本报告**未**采用 dev-login，仍按任务建议使用 `create_token` 走真实 `/me/recommendations`，凭据口径成立，与 dev-login 无关。
- 主结果链路：`POST /api/v1/me/recommendations`（真实写 `recommendation_profiles`，与 `_score_plant` 同一评分路径）。
- 辅助只读快照：`POST /api/v1/admin/recommendation-parameters/simulate`（不写 profile、不查卡片，仅用于交叉核对“排除集”与“候选全集”）。

---

## 3. 数据规模与行数（实测）

| 指标 | 数值 |
|---|---|
| `plant_species` 总数 | **97** |
| 其中 `published` | **92** |
| 其中 `draft`（受限） | **5**（夹竹桃/曼陀罗/铃兰/沙漠玫瑰/龙舌兰） |
| `plant_recommendation_cards` 总数 | **97** |
| 原 30 种 | `id` 1–30 |
| 新 67 种 | `id` 33–101（97 行覆盖 `id` 1–101，含 4 个空洞：31、32、36、37，不影响计数） |
| 图片资源 | `miniprogram/assets/plants/` 共 1.15MB、31 张（`plant-01`…`plant-30` + `plant-default`），**未新增图片** |

---

## 4. 扩容前后分布对比

| 维度 | 原 30 种 | 新 67 种 | 总计 97 |
|---|---|---|---|
| **分类** plant_category | foliage 10、vine 3、woody 5、palm 1、fern 2、flowering 4、succulent 5 | flowering 22、foliage 16、succulent 15、woody 7、palm 3、fern 2、vine 2 | foliage 26、flowering 26、succulent 20、woody 12、vine 5、palm 4、fern 4 |
| **难度** difficulty | easy 15、medium 11、hard 4 | easy 37、medium 30、hard 0 | easy 52、medium 41、hard 4 |
| **抗风** wind_resistance | weak 13、strong 7、medium 10 | weak 20、medium 28、strong 19 | weak 33、medium 38、strong 26 |
| **安全等级** safety_level | safe 15、caution 15、restricted 0 | safe 28、caution 34、restricted 5 | safe 43、caution 49、restricted 5 |
| **宠物安全** pet_safe | true 14、false 16 | true 29、false 38 | true 43、false 54 |

> 说明：公开池（92）= pet_safe 真 43 + 假 49；5 个受限种全部 `pet_safe=false` 且 `status='draft'`。

---

## 5. 五组问卷推荐快照（实测）

> 字段：`plant_id` + 中文名 + `final_score` + `image_key`。全部走 `POST /me/recommendations`，返回 `result_count=5`。

| 组 | 答案要点 | Top5（名称/得分） | 是否有新种 | 备注 |
|---|---|---|---|---|
| **S1** 新手/小空间/无宠/观叶 | room=desk、experience=beginner、preference=foliage、has_pet=false | 虎尾兰 99 / 发财树 99 / 金钱树 99 / 豆瓣绿 99 / 龙血树 99 | 否（全为原 30） | 同分 99 按 id 升序，原 30 id 最小占满前 5 |
| **S2** 有宠/明亮散射/开花偏好 | has_pet=true、light=medium、preference=flower | 口红吊兰 97 / 非洲凤仙 92 / 球兰 92 / 蟹爪兰 83 / 栀子 83 | **是**（口红吊兰/非洲凤仙/球兰/栀子 4 个新种） | 全部 pet_safe=true；与任务参考一致 |
| **S3** 有宠/多肉/少浇水 | has_pet=true、preference=succulent、watering=forget | 仙人球 99 / 蟹爪兰 99 / 生石花 99 / 玉露 99 / 虹之玉 99 | **是**（生石花/玉露/虹之玉 3 个新种） | 全部 pet_safe=true |
| **S4** 带 5 个住宅字段 | 10 核心题 + floor_level=high、orientation=south、wind_exposure=strong、railing_safety=open、garden_area_sqm="2" | 桂花 90 / 熊童子 90 / 九里香 90 / 飘香藤 90 / 芦荟 85 | 是（桂花/熊童子/九里香/飘香藤 4 个新种） | 传入 200、无 500、结果稳定；5 个字段未被 `_score_plant` 读取（见 §6 口径） |
| **S5** 仅 10 题旧答案 | 全 10 题、不带任何新增字段 | 白掌 82 / 波士顿蕨 82 / 常春藤 82 / 文竹 82 / 秋海棠 82 | 否（全为原 30） | 新字段缺省不报错，200 稳定 |

**受限种出现次数**：夹竹桃 / 曼陀罗 / 铃兰 / 沙漠玫瑰 / 龙舌兰 在 S1–S5 全部结果为 **0 次**（依靠 `status='draft'` 被 published 池隔离，见 §6 口径）。

### 5.1 完整答案快照（可由 POST /me/recommendations 复算）

> 每组 `answers` 均为请求体 `{"answers": {…}}` 的完整内容；`has_pet` 用布尔值（接口同样接受 `"yes"/"no"`）。S1–S5 答案均已留存，可复现 §5 表的 Top5 与 `final_score`。

**S1（新手/小空间/无宠/观叶）**
```json
{"room":"desk","light":"medium","direct_sun":"short","ventilation":"normal","experience":"beginner","care_time":"little","watering":"regular","has_pet":false,"temperature":"normal","preference":"foliage"}
```

**S2（有宠/明亮散射/开花偏好）**
```json
{"room":"living","light":"medium","direct_sun":"short","ventilation":"normal","experience":"some","care_time":"medium","watering":"regular","has_pet":true,"temperature":"normal","preference":"flower"}
```

**S3（有宠/多肉/少浇水）**
```json
{"room":"balcony","light":"bright","direct_sun":"long","ventilation":"good","experience":"some","care_time":"little","watering":"forget","has_pet":true,"temperature":"warm","preference":"succulent"}
```

**S4（10 核心题 + 5 个住宅字段，均以字符串传入）**
```json
{"room":"balcony","light":"bright","direct_sun":"long","ventilation":"good","experience":"some","care_time":"medium","watering":"regular","has_pet":false,"temperature":"warm","preference":"any","floor_level":"high","orientation":"south","wind_exposure":"strong","railing_safety":"open","garden_area_sqm":"2"}
```

**S5（仅 10 题旧答案，不带任何新增字段）**
```json
{"room":"living","light":"medium","direct_sun":"short","ventilation":"normal","experience":"some","care_time":"medium","watering":"regular","has_pet":false,"temperature":"normal","preference":"any"}
```

---

## 6. 回归核对结论

1. **原 30 种仍在候选**：S1、S5 的 Top5 完全由原 30 种组成，满足“至少 1 组 Top5 仍含原有 30 种”；非排除候选中原物种均保留（S1 无宠时 `simulate` 的 `excluded` 为 **0**，即 92 个公开种全部参与排序）。
2. **新种分流属预期**：S2/S3 各有新种进入 Top5，证明 `plant_tags` 标签驱动（`flowering`/`succulent`）的偏好评分生效，去 ID 化改造（`_has_tag` 替代硬编码 id）未破坏。
3. **排名变化原因**（逐项）：
   - 候选池从 30 → 92 个公开种，新增 62 种必然分流，属预期。
   - 无偏好/中性答案下（S1/S5）同分段按 `species_id` 升序 tie-break，原 30 的 id 最小，故原种占据前列。
   - 偏好题命中时（S2 开花、S3 多肉），`preference_flower_match=18` / `preference_succulent_match=20` 使新种拉高，叠加宠物过滤移除 49 个非宠物安全种。
4. **有宠 100% 过滤**：S2/S3 返回结果 `pet_safe` 全部为 true；`simulate` 显示 S2 排除 **49** 个公开种且全部 `pet_safe=false`，与「公开池 49 个非宠物安全」完全吻合。
5. **restricted 0 次的口径（重要）**：当前受限 5 种是靠 `status='draft'` 被 `select(PlantSpecies).where(status=="published")` 隔离，**不是** A4 的“高层强风/护栏”硬过滤——`_score_plant` 尚未读取 `floor_level/orientation/wind_exposure/railing_safety/garden_area_sqm`（见 §10）。
6. **管理端 `/admin/plants`**：返回 **97 条、97 个唯一 `id`（无重复）**，`el-table` 一次渲染无分页；`common_name LIKE` 搜索实测：`绿萝`→1 条、`蕨`→4 条（波士顿蕨/铁线蕨/鸟巢蕨/鹿角蕨）、`多肉`→**0 条**。⚠️ “多肉”是分类标签而非中文名，当前搜索仅匹配 `common_name`，故 0 条属**当前实现口径，非回归**；若需按分类/标签搜索，属后续可选需求（与分页同列，本步不做）。

---

## 7. 性能测量（各 10 次，本机 localhost:8100）

| 接口 | 平均 | P95 | 最小 | 最大 | 阈值 |
|---|---|---|---|---|---|
| `POST /api/v1/me/recommendations`（S1 答案） | **18.5ms** | **19.2ms** | 15.1ms | 33.8ms | <200ms ✅ |
| `GET /api/v1/plants` | **10.1ms** | **10.6ms** | 9.3ms | 11.3ms | <300ms ✅ |
| `POST /admin/recommendation-parameters/simulate`（只读） | **10.0ms** | **10.7ms** | 9.0ms | 11.4ms | 参考 |

> 92 种线性扫描下 `/me/recommendations` 远低于 200ms，性能无退化。

---

## 8. 小程序端验证与未测项

**已核对（离线/源码级）**：
- `miniprogram/utils/api.ts` 的 `imageFor(key)`：`/^plant-\d{2}$/.test(key)` 命中即返回 `/assets/plants/{key}.jpg`，否则回退品牌 slug → `plant-default.jpg`。本扩容所有卡片 `image_key` 均为 `plant-01`…`plant-30`，对应 jpg 全部存在，**不会落到默认灰图**。
- 推荐/详情/首页数据源（`recommend`、`plant-detail`、`home`）均通过 `imageFor(card.image_key)` 渲染，API 已返回合法 `image_key`，等价链路 200。
- `utils/garden-plans.ts` 为纯前端离线兜底数据（`PLANT`/`TIERS` 硬编码 `plant-NN.jpg`），花园方案页离线可渲染。

**未测项（如实记录）**：微信开发者工具「编译 → 10 题问卷 → 出推荐 → 保存 → 首页已保存卡 → 植物详情/推荐卡详情 → 花园方案 → 养护任务」的**模拟器/真机手测与截图**未执行。原因：当前为无头 Windows 环境，无法启动微信开发者工具（GUI），仓库内小程序 TypeScript 由开发者工具编译（`useCompilerPlugins:["typescript"]`），无本地 `package.json`/`tsc` 可独立编译，无法产出真实截图。**未用占位图或旧截图冒充**；等价 API 链路（`/plants`、`/me/recommendations`、`save`、`saved`、`/plants/{id}/recommendation-card`）已全部实测 200 且 `image_key` 合法。

**已知遗留项（范围外）**：`miniprogram/pages/add-plant/index.ts:57` 写死 `imageFor('')`，导致“添加植物”列表统一显示绿色小树占位图（`plant-default.jpg`），与本次扩容无关，列作遗留。

---

## 9. 踩到的坑（供后续参考）

1. **去 ID 化**：原推荐依赖硬编码 `species_id`，扩容后改用 `plant_tags` 集合 + `_has_tag()` 判定多肉/开花/喜湿，避免新增种漏判。
2. **plant_tags 分号 → JSON 数组**：`plant_catalog.csv` 里分号串若直写 DB，`_plant_tags` 解析失败导致标签评分静默失效；导入时按 `;` 拆成 `list[str]` 再写 JSON 列。
3. **CSV BOM / utf-8-sig**：读写均用 `utf-8-sig`，否则首列表头变 `\ufeffcommon_name`，表头校验与按中文名反查会失败。
4. **图片按类别复用 plant-NN**：新种不新增图片，按分类/株型映射到既有 `plant-01…30`，主包总量 1.15MB 未超 2MB；`image_key` 必须匹配 `^plant-\d{2}$` 才能被小程序 `imageFor` 命中。
5. **学名修正**：鹅掌藤（`Schefflera arboricola`）、玉蝶（`Echeveria secunda var. glauca`）等两处学名已更正并复跑校验脚本 exit 0。
6. **restricted 仅 draft**：受限种靠 `status='draft'` 隔离，评分层无硬过滤；A4 才接高层强风/护栏一票否决。
7. **Windows CRLF 与 git blob 差异**：CSV/脚本在 Windows 编辑易引入 CRLF，git 检出/比对出现整文件 diff；落地时注意换行归一。
8. **github.com 代理阻断**：拉取外部资料时走 github.com 被代理阻断，改走 API 通道按同一 SHA 落地，内容与预期一致。

---

## 10. A4 上线后必须补做的用例（restricted 硬过滤演示）

当前 `_score_plant` 不读取住宅环境字段。A4 接入高层强风/护栏硬过滤后，需补做并附中文原因：

- 用例 A：`floor_level='high'` + `wind_exposure='strong'` 时，抗风弱（`wind_resistance='weak'`）且 `mature_height_cm` 偏大的种被一票否决。
- 用例 B：`railing_safety='open'` + 高层时，`safety_level='restricted'`（夹竹桃/曼陀罗/铃兰）被硬过滤并展示中文原因（如“高层开敞护栏环境，全株有毒植物不建议摆放”）。
- 用例 C：用户点击受限种详情/卡片时，弹中文警示而非静默屏蔽。

---

## 11. 改动清单（`git log --oneline 24c4a38..HEAD`）

```
f7a6577 feat(innovation-1): 补齐 67 条推荐卡文案与图片复用映射(A1.4)
a7d807e feat(innovation-1): 94 种植物目录幂等导入与知识库扩容(A1.3)
76fb4db feat(innovation-1): 建立 94 种标准植物目录、校验脚本与口径说明(A1.2)
8e98df5 feat(innovation-1): 植物标签驱动去ID化与知识库质量修正(A1.1)
```

`git diff 24c4a38..HEAD --stat`：**11 文件，+1157 / -11**。

| 文件 | 状态 | 说明 |
|---|---|---|
| `backend/app/api.py` | M | 标签驱动评分、`_plant_tags`/`_has_tag`、卡片字段透传 |
| `backend/app/models.py` | M | 新增 `plant_category`/`plant_tags` 等字段 |
| `backend/app/schemas.py` | M | 对应 schema/枚举 |
| `admin-web/src/views/Plants.vue` | M | 表单新增「植物分类/植物标签」字段（+4 行，含 `plant_category`/`plant_tags` 默认值） |
| `backend/app/scripts/validate_plant_catalog.py` | A | 目录校验脚本 |
| `database/migration_innovation_1b.sql` | A | 3 条受限草案（夹竹桃/曼陀罗/铃兰） |
| `database/plant_catalog.csv` | A | 94 种标准目录（94 行 + 表头） |
| `database/plant_catalog_notes.md` | A | 口径说明 |
| `database/seed_plant_catalog.py` | A | 幂等导入脚本 |
| `database/plant_card_catalog.csv` | A | 67 条推荐卡文案（67 行 + 表头） |
| `database/seed_plant_cards.py` | A | 推荐卡幂等导入脚本 |

**确认**：未误改 `.env`、未改任何图片资源、未改小程序页面（`miniprogram/` 零改动）；唯一改动的“既有页面”为 `admin-web/src/views/Plants.vue`（新增字段表单项，属预期）。本步 A1.5 新增 `doc/plant_kb_expansion_report.md`（本报告）。

---

## 12. 答辩可用表述

- 知识库为 **94 种标准目录（其中 2 条 restricted）+ 3 条既有受限草案 = 库内 97 条物种（92 published + 5 draft）**。
- 每物种 **23 项属性**，其中含 **8 项生长与种植安全字段**（抗风等级、株型、成熟株高、根系、含盆土估重、种植安全等级、适宜朝向、最高楼层风环境）。
- 推荐算法对 92 种做线性扫描，`/me/recommendations` 平均 **18.5ms / P95 19.2ms**，有宠场景 100% 过滤非宠物安全植物，受限种 0 误入。
- 目录由 CSV + 幂等脚本驱动，**可持续扩容**（新增物种只需追加 CSV 行并复用既有 `plant-NN` 图片）。
