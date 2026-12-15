# PlantMate

PlantMate 是一个植物推荐与养护管理系统，包括微信小程序、Vue 管理后台、FastAPI 服务和 MySQL 数据库。

## 已实现功能

- 小程序：微信登录、植物测评、个性化推荐、植物收藏与添加、养护任务、提醒设置、AI 养护助手、个人资料。
- 管理端：数据概览、用户查看、植物知识库、测评题目与权重、推荐参数与模拟试算、AI 聊天记录。
- 后端：用户鉴权、推荐评分、养护任务、订阅提醒、AI 会话、管理接口。

## 项目目录

```text
PlantMate/
├─ admin-web/       Vue 3 管理后台
├─ backend/         FastAPI 后端
├─ database/        MySQL 初始化脚本
├─ miniprogram/     微信小程序
├─ scripts/         Windows 启停脚本
├─ materials/       植物数据来源与演示材料
├─ doc/             Word 版需求、数据库、技术、UI 与部署文档
└─ uploads/         运行时上传目录
```

首次部署和日常启动请阅读 [部署教程](doc/PlantMate_部署教程.docx)。

- 后端接口文档：http://127.0.0.1:8100/docs
- 管理后台：http://127.0.0.1:5174
- 默认管理员：`admin / PlantMate123!`
