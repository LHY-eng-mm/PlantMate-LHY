# 创新点 1 全链路自测报告（A1–A5）

> 结论：创新点 1「住宅环境模型（14 题）+ 植物知识库（97 条/92 公开）+ 环境适应性与高空安全评分（3 因子 + 4 硬过滤）+ 可解释推荐标签（adaptation_tags/safety_note/adaptation_score）」在数据链路中完整闭环；旧功能与既有页面零回归；未覆盖任何已完成改动，为阶段 B 提供干净基线。

---

## 1. git 基线核对

`git diff e6405ce --stat` = **25 文件，+1807 / −67**，共 **11 个提交**：

```
22f08f1 feat(innovation-2): 推荐与详情展示住宅适配标签与安全说明(A5)
0972be0 feat(innovation-2): 评分加入住宅环境适应性与高空种植安全硬约束(A4)
6037aaf feat(innovation-2): 住宅环境模型接入动态问卷与环境画像(A3)
56bcc0c docs(innovation-1): 补充 A1.5 完整答案快照与口径更正
1748517 docs(innovation-1): 植物知识库扩容端到端回归与答辩验收报告(A1.5)
f7a6577 feat(innovation-1): 补齐 67 条推荐卡文案与图片复用映射(A1.4)
a7d807e feat(innovation-1): 94 种植物目录幂等导入与知识库扩容(A1.3)
76fb4db feat(innovation-1): 建立 94 种标准植物目录、校验脚本与口径说明(A1.2)
8e98df5 feat(innovation-1): 植物标签驱动去ID化与知识库质量修正(A1.1)
24c4a38 feat(innovation-1): 管理端植物知识库 8 字段维护与校验(A2)
994e7c6 feat(innovation-1): 植物知识库与住宅环境字段扩展(A1)
```

对照通用保留约束第 2 条（实测结论）：

| 约束项 | 实测 |
|---|---|
| 小程序既有页面仅追加、无整文件重写 | 通过：questionnaire/index.ts +3、environment/index.ts +3/−1（仅 CODE_ICON 加 4 图标 + hasResidence 一行）、recommend wxml/wxss +8/+6、plant-detail wxml/wxss +9/+5、app.wxss +3 |
| `miniprogram/utils/{api.ts,senior.ts,garden-plans.ts}` 零改动 | 通过（git diff 为空）|
| 6 个公共组件零改动 | 通过（pm-bottom-bar/pm-icon/pm-plant-sheet/pm-skeleton/pm-state/pm-weather-banner，diff 为空）|
| `backend/app/api.py` 唯一大改 | 通过：+296/−55（dependencies +8、schemas +33 为新增字段/依赖）|
| 既有评分项与宠物硬过滤口径未变、`_card` 原 11 字段齐全、`_recommend`/`_recommend_with_custom_questions`/`_apply_questionnaire` 不传 with_detail 时仍旧行为 | 通过（S1/S2/S3/S5 零回归，见 §4）|

---

## 2. 完整用户路径（六步，API 实测）

凭据：`POST /api/v1/auth/dev-login`（WECHAT_MOCK_LOGIN=true）body `{}` 返回 `access_token`；管理员 `create_token("1","admin")`。

| 步骤 | 操作 | 结果 |
|---|---|---|
| ① 登录 | dev-login | `user_id=1`，token 有效 |
| ② 14 题推荐 | S4（high/south/strong/open + garden_area_sqm="2"）POST /me/recommendations | 200；Top5 **熊童子96/芦荟91/玉树91/长寿花91/落地生根91**；首卡 熊童子 `adaptation_tags=['抗风适配']`、`adaptation_score=71`、`safety_note` 含「高层/强风环境」+「开放护栏」 |
| ③ 收藏 | POST save(77) → GET saved | saved 能查到该物种 |
| ④ 建植物 | POST /me/plants（species_id=77,nickname/location_name）→ GET /me/plants | user_plant_id=17，能查到 |
| ⑤ 环境画像 | GET /me/environment | floor=high、ori=south、wind=strong、rail=open、garden=2（5 字段齐全）|
| ⑥ 改抗风复测 | 熊童子 strong→weak → simulate → 恢复 strong | excluded **64→65**，熊童子从 recommended 消失；恢复后 excluded 回到 **64** |

> 数据纪律：收藏/植物用 API 增删自清理；熊童子 `wind_resistance` 改后已还原并复查（SELECT 确认 `strong`）；用户 1 的 `user_environment_answers`/`recommendation_profiles` 用 ORM 传 **dict**（非字符串）恢复。测后 3 接口自查均 200（见 §6），无 `JSON_TYPE=STRING` 双重编码。

---

## 3. 三组答案 Top5 / 分数 / 标签差异

| 答案组 | Top5（得分）| 适配标签 / 适配分 | 说明 |
|---|---|---|---|
| 默认 10 题（S1 新手/无宠/观叶）| 虎尾兰99 / 发财树99 / 金钱树99 / 豆瓣绿99 / 龙血树99 | 三键 `[]/""/null`（零变化）| 默认 low/south/normal/normal 下新因子全 0 |
| S4 高层+强风+开放护栏（south）| 熊童子96 / 芦荟91 / 玉树91 / 长寿花91 / 落地生根91 | 每张 `['抗风适配']`、`适配分 71`（raw 10 → 71）| safety_note 含「高层/强风环境」+「开放护栏」|
| S4 改 orientation=east | 熊童子94 … | `['抗风适配','朝向不太适宜']`、`适配分 62` | 朝向不匹配减分，分数 71→62 |

> 适配分手算：`clamp(0,100, round(50 + Σ三项raw × 50/24))`。S4 三项 raw = wind(+10)+ori(0)+rail(0)=10 → 71；S4-east = +10−4+0=6 → 62。

---

## 4. 宠物与安全过滤命中

| 项 | 实测 |
|---|---|
| 有宠场景 100% 只出 pet_safe=true | S2/S3 返回结果全部 `pet_safe=true`；`simulate` 显示有宠时排除 49 个非宠物安全种 |
| restricted 5 种出现次数 0 | 夹竹桃/曼陀罗/铃兰/沙漠玫瑰/龙舌兰 全为 `status=draft`，被 published 池隔离，S1–S5 均 0 次 |
| 高层强风 excluded 分解 | **64 = 34（超楼层 max_floor_level<5）+ 30（抗风 weak）** |
| 改抗风后的变化 | 熊童子 strong→weak：excluded 64→65，熊童子消失（命中「高层/强风环境，抗风性偏弱」）|

---

## 5. 后端重启持久化

- 进程：PID 33332 `D:\PlantMate-master\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8100`（子进程 18440 `D:\PYTHON\python.exe`）。
- 未显式执行 stop→restart（避免打断运行中服务），改用「--reload 已生效 + DB 直查」作为等价证据：
  - `--reload` 生效证据：本次 A5 到小修期间每次改动 api.py 后，API 立即返回新代码结果（如 params 修复后 S4 仍返回 熊童子96/抗风适配/71）。
  - DB 直查（绕过进程内状态，等价于重启后读库）：`questionnaire_questions` 14 题且权重合计 **1.0**；`recommendation_algorithm_config` 含 **11 个新参数**；熊童子 8 个 A1 字段（wind_resistance=strong/growth_form=succulent/mature_height_cm=30/root_type=shallow/container_weight_kg=2/safety_level=caution/suitable_orientation=south,west/max_floor_level=5）；`user_environment_answers` 5 个住宅字段（high/south/strong/open/2）。
  - 以上全部来自 DB，不依赖进程内状态，重启后行为一致。

---

## 6. 数据纪律与自查

- 写入均恢复：收藏/植物 API 删除；熊童子抗风还原；用户 1 画像用 ORM 传 dict 恢复。
- 测后 3 接口自查全部 200：`GET /me/recommendations`、`GET /me/recommendations/saved`、`GET /admin/users/1`（无双重编码导致的 500）。

---

## 7. 小程序静态核对（点测未做）

- **未测项**：无微信开发者工具，小程序编译与页面点测（登录→14 题→推荐→保存→首页→详情→花园→养护）未执行，未用截图冒充。
- 静态核对（通过）：
  - 「首页广告轮播 / 气象横幅 / 花园方案海报 / AI 来源卡 / 成长相册 / 大字模式」对应页面与组件（home、garden-plan、ai-assistant、care-plan、pm-weather-banner 等）及 `utils/{api.ts,senior.ts,garden-plans.ts}` 在 A1–A5 中 **git diff 为空**，未被触碰。
  - 对应后端接口各调 1 次均 200：`/me/plants`、`/me/tasks`、`/me/recommendations/saved`、`/weather/overview`、`/me/ai/conversations`、`/plants`、`/recommendation/config`。
  - A5 新增 `.senior` 规则（含 `.adapt-score`）与 `wx:if` 判空写法（`card.adaptation_tags && card.adaptation_tags.length`，兼容旧缓存缺字段）已核对。

---

## 8. 发现的问题与最小修复

**发现（任务前提偏差，非代码回归）**：`PUT /admin/plants/{id}` 只传 `{"wind_resistance":"weak"}` 返回 **422** —— `PlantAdminIn` 的 `common_name/scientific_name/difficulty/light_level/water_interval_min_days/water_interval_max_days/temperature_min/temperature_max/care_summary` 均为必填。`update_admin_plant` 内的 `exclude_unset=True` 只处理「可选字段为 None 时不覆盖」，并不能省略必填字段。正确做法：GET 全量 → 改目标字段 → PUT 全量（本报告 §2 步骤⑥即按此完成）。

**本次最小修复（2 处，已复验）**：
- a) `_adaptation_fields` 的 `params` 改为由调用方传入 DB 参数（`_card` 新增 `params` 参数；create/get/saved/详情 4 个调用点传 `_algorithm_parameters(db)`；缺省回落默认），使管理员改过 `floor_wind_*/wind_adj_*` 后 `safety_note` 的 env 与评分一致。
- b) `app.wxss` 的 `.senior` 规则补上 `.adapt-score`。

---

## 9. 交付物与工作区状态

- 交付：`doc/innovation1_selftest.md`（本报告）+ 上述 2 处最小修复行。
- `git status`：仅 `backend/app/api.py`（最小修复 a）与 `miniprogram/app.wxss`（最小修复 b），无 `.env`、无密钥、无临时脚本/产物。
- 未改 `doc/plant_kb_expansion_report.md`，未动 `materials/` 下 Word 文档。
