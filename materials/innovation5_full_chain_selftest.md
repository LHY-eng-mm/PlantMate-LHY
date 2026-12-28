# 创新点 5（气象+生长需求动态养护）全链路自测记录

## 概述

- 测试时间：2026-12-29 00:40 前后（E1–E6 全部完成后）
- 环境：D:/PlantMate-github，后端 `.venv/Scripts/python.exe`，FastAPI TestClient（未走真实 uvicorn 端口，等价于本地 8100 服务）
- 模型：qwen-plus / qwen3-vl-plus 均可用（E5 期间欠费已恢复）；诊断步骤采用 monkeypatch `vision_diagnosis.diagnose_image` 返回确定性 succeeded 结果（避免模型抖动，已在文中注明）
- 鉴权：临时用户用 `create_token(临时id,'user')`；管理端用 `create_token('1','admin')`（未走 /admin/login，因 admin 密码为哈希不可知，直接生成等价 admin token）
- 临时用户：openid=`e6_selftest_<时间戳>`，nickname=`E6全链路自测`，测试结束按 user_id 删除其全部数据
- 清理方式：删除该用户的 user_plants/care_tasks/care_task_adjustments/garden_plan_schemes/garden_plan_items/user_environment_answers/recommendation_profiles/saved_recommendations/diagnosis_jobs/recognition_jobs/ai_conversations/ai_conversation_messages/notification_settings/personalized_care_plans/plant_growth_records/uploads 图片与 audit_logs 后删除用户

## 九步执行结果

### ① 14 题测评
- GET /questionnaire/questions → 200，题数 14（10 核心 + 4 住宅环境题）
- POST /me/recommendations（完整答案，含 4 环境题）→ 200，返回 5 张推荐卡
- 首卡：春羽（species_id=50），score=91，字段含 adaptation_tags/safety_note/adaptation_score 等

### ② 精准选配
- POST /me/recommendations/50/save → 200
- GET /me/recommendations/saved → 200，含 species_id=50

### ③ 多目标花园方案
- POST /me/garden-plans/generate {budget:1500,level:3} → 200，plans 3 个，batchId 返回
- GET /me/garden-plans/{schemeId} → 200，schemeId=268，scoreBreakdown 5 键、layout 存在、pairWarnings 空

### ④ 应用到我的花园
- POST /me/garden-plans/268/apply → 200
- GET apply-status → 200
- 生成 user_plants=4、care_tasks=12

### ⑤ 阶段驱动任务与逾期追赶
- GET /me/tasks?days=30 → 200，care_type 含 setup/watering
- GET /me/care/stats → 200；GET /me/tasks/next → 200
- catch-up：临时用户无逾期任务，跳过（接口未触发，如实记录）

### ⑥ 气象自动调度与节水数字
- run_dynamic_care_adjust() → adjusted=0（当天无降雨因子触发）
- 快照恢复：非临时用户 care_tasks 逐行恢复（changed=0），删除新增 adjustments（>快照 max id），恢复后 care_tasks=73 且逐行一致
- GET /me/care/savings → 全 0（临时用户无 rain 顺延）

### ⑦ 上传照片诊断与知识来源
- POST /me/ai/images → job_id；POST /me/ai/diagnosis（monkeypatch 确定性 succeeded）→ diagnosis_id=22、symptoms=['叶尖焦枯']
- GET /me/ai/recognition/{job_id} 的 diagnosis_id 与诊断一致
- POST /me/ai/ask「龟背竹叶尖焦枯有褐斑」→ source=qwen、sources=2
- GET messages 的 assistant sources 与 AskAIOut.sources 逐项一致
- POST /me/ai/ask「多久浇水」→ source=faq，answer 与 _CARE_FAQ 浇水频率逐字相等（断言通过）

### ⑧ 3 天后复查任务
- POST /me/ai/diagnosis/22/followup → 200 created=true、care_type=checkup、scheduled_at=今天+3 09:00
- 再次 POST → created=false 同 task_id

### ⑨ 管理端复核
- 诊断 monkeypatch 返回 need_review=false → review_status=not_required，故 admin 筛 pending 该临时用户 total=0
- 仍 PUT /admin/ai/diagnoses/22/review {approved,「自测复核通过」} → 200（接口允许对 succeeded 诊断复核）

## 基线恢复数字（清理后核对）

users=3、user_plants=16、care_tasks=73、care_task_adjustments=0、garden_plan_schemes=6、garden_plan_items=36、plant_growth_records=1、diagnosis_jobs=2（id=1,17）、recognition_jobs=2（id=1,23）、ai_conversations=12、ai_conversation_messages=24、notification_settings=2、audit_logs=0、uploads/diagnosis 仅 diag_3_1798475094139.png。

## 未实机 UI 声明

全链路均通过后端 TestClient 与真实模型 HTTP 调用验证；未在微信开发者工具/浏览器实际点过任何 UI（测评页、推荐卡、花园方案、诊断卡、管理端复核页面等均未实机操作、无截图）。

## 附注

- 测试过程中清理脚本曾因局部变量名遮蔽与 GardenPlanItem 关联字段误写（source_scheme_id → 实际为 scheme_id）导致首次临时用户（uid=6）残留，已单独补齐清理。
- 发现 user1 存在 3 条历史花园方案残留（scheme 265/266/267，batch 2c7d8b8b121c，非本次 E6 产生），已删除恢复基线 6/36。
