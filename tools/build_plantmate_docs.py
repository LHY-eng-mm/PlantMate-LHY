from pathlib import Path
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "doc"
OUT.mkdir(exist_ok=True)
BLUE, DARK, HEADER_FILL = "2E74B5", "1F4D78", "E8EEF5"
MUTED = RGBColor(90, 100, 110)


def shade(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd")) or OxmlElement("w:shd")
    if shd.getparent() is None:
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_width(cell, dxa):
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_w = tc_pr.find(qn("w:tcW")) or OxmlElement("w:tcW")
    if tc_w.getparent() is None:
        tc_pr.append(tc_w)
    tc_w.set(qn("w:w"), str(dxa)); tc_w.set(qn("w:type"), "dxa")


def configure_table(table, widths):
    table.alignment = WD_TABLE_ALIGNMENT.CENTER; table.autofit = False
    tbl_pr = table._tbl.tblPr
    tbl_w = tbl_pr.find(qn("w:tblW")) or OxmlElement("w:tblW")
    if tbl_w.getparent() is None: tbl_pr.append(tbl_w)
    tbl_w.set(qn("w:w"), "9360"); tbl_w.set(qn("w:type"), "dxa")
    tbl_ind = tbl_pr.find(qn("w:tblInd")) or OxmlElement("w:tblInd")
    if tbl_ind.getparent() is None: tbl_pr.append(tbl_ind)
    tbl_ind.set(qn("w:w"), "120"); tbl_ind.set(qn("w:type"), "dxa")
    grid = table._tbl.tblGrid
    for child in list(grid): grid.remove(child)
    for width in widths:
        col = OxmlElement("w:gridCol"); col.set(qn("w:w"), str(width)); grid.append(col)
    for row in table.rows:
        tr_pr = row._tr.get_or_add_trPr()
        cant_split = OxmlElement("w:cantSplit")
        tr_pr.append(cant_split)
        for index, cell in enumerate(row.cells):
            set_cell_width(cell, widths[index]); cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            tc_pr = cell._tc.get_or_add_tcPr(); mar = tc_pr.find(qn("w:tcMar")) or OxmlElement("w:tcMar")
            if mar.getparent() is None: tc_pr.append(mar)
            for side, value in (("top", 80), ("bottom", 80), ("start", 120), ("end", 120)):
                node = mar.find(qn(f"w:{side}")) or OxmlElement(f"w:{side}")
                if node.getparent() is None: mar.append(node)
                node.set(qn("w:w"), str(value)); node.set(qn("w:type"), "dxa")


def repeat_table_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)


def base_doc(title, subtitle):
    doc = Document(); section = doc.sections[0]
    section.page_width, section.page_height = Inches(8.5), Inches(11)
    section.top_margin = section.bottom_margin = section.left_margin = section.right_margin = Inches(1)
    section.header_distance = section.footer_distance = Inches(0.492)
    styles = doc.styles; normal = styles["Normal"]
    normal.font.name = "Microsoft YaHei"; normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    normal.font.size = Pt(10.5); normal.paragraph_format.space_after = Pt(6); normal.paragraph_format.line_spacing = 1.25
    for name, size, color, before, after in (("Title",24,DARK,0,12),("Heading 1",16,BLUE,18,10),("Heading 2",13,BLUE,14,7),("Heading 3",12,DARK,10,5)):
        style = styles[name]; style.font.name = "Microsoft YaHei"; style._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
        style.font.size = Pt(size); style.font.color.rgb = RGBColor.from_string(color); style.font.bold = True
        style.paragraph_format.space_before = Pt(before); style.paragraph_format.space_after = Pt(after)
    for name in ("List Bullet", "List Number"):
        style = styles[name]; style.font.name = "Microsoft YaHei"; style._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
        style.paragraph_format.left_indent = Inches(0.375); style.paragraph_format.first_line_indent = Inches(-0.188)
        style.paragraph_format.space_after = Pt(4); style.paragraph_format.line_spacing = 1.25
    header = section.header.paragraphs[0]; header.text = "PlantMate 项目交付文档"
    header.runs[0].font.size = Pt(9); header.runs[0].font.color.rgb = MUTED
    footer = section.footer.paragraphs[0]; footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT; footer.add_run("PlantMate  ·  ")
    fld = OxmlElement("w:fldSimple"); fld.set(qn("w:instr"), "PAGE"); footer._p.append(fld)
    doc.add_paragraph(title, style="Title")
    p = doc.add_paragraph(); r = p.add_run(subtitle); r.italic = True; r.font.color.rgb = MUTED
    doc.add_paragraph("版本：V2.0（按当前代码修订）    日期：2026年8月22日")
    return doc


def add_table(doc, headers, rows, widths):
    table = doc.add_table(rows=1, cols=len(headers), style="Table Grid")
    for i, header in enumerate(headers):
        cell = table.rows[0].cells[i]; cell.text = header; shade(cell, HEADER_FILL)
        for run in cell.paragraphs[0].runs: run.bold = True
    repeat_table_header(table.rows[0])
    for row in rows:
        cells = table.add_row().cells
        for i, value in enumerate(row): cells[i].text = str(value)
    configure_table(table, widths); doc.add_paragraph(); return table


def bullets(doc, items):
    for item in items: doc.add_paragraph(item, style="List Bullet")


def numbers(doc, items):
    numbering = doc.part.numbering_part.element
    style_num_id = int(doc.styles["List Number"]._element.pPr.numPr.numId.val)
    base_num = next(n for n in numbering.findall(qn("w:num")) if int(n.get(qn("w:numId"))) == style_num_id)
    abstract_id = base_num.find(qn("w:abstractNumId")).get(qn("w:val"))
    used = [int(n.get(qn("w:numId"))) for n in numbering.findall(qn("w:num"))]
    num_id = max(used, default=0) + 1
    num = OxmlElement("w:num"); num.set(qn("w:numId"), str(num_id))
    abstract = OxmlElement("w:abstractNumId"); abstract.set(qn("w:val"), abstract_id); num.append(abstract)
    override = OxmlElement("w:lvlOverride"); override.set(qn("w:ilvl"), "0")
    start = OxmlElement("w:startOverride"); start.set(qn("w:val"), "1"); override.append(start); num.append(override)
    numbering.append(num)
    for item in items:
        p = doc.add_paragraph(item, style="List Number")
        num_pr = p._p.get_or_add_pPr().get_or_add_numPr()
        num_pr.get_or_add_ilvl().val = 0
        num_pr.get_or_add_numId().val = num_id


def save(doc, name):
    path = OUT / name; doc.save(path); print(path)


def build_prd():
    doc = base_doc("PlantMate 需求说明书", "微信小程序、管理后台与后端服务的已实现功能说明")
    doc.add_heading("1. 项目定位", 1); doc.add_paragraph("PlantMate 面向家庭植物养护场景，通过环境测评生成植物推荐，并提供植物档案、养护任务、提醒与 AI 问答。管理人员负责维护植物知识、测评内容、推荐参数及 AI 会话记录。")
    doc.add_heading("2. 使用角色", 1)
    add_table(doc,["角色","使用入口","职责"],[["小程序用户","微信小程序","完成测评、查看推荐、管理植物与养护任务、使用 AI 助手"],["管理员","Web 管理后台","查看业务数据并维护植物、题目、推荐参数和聊天记录"]],[1700,2100,5560])
    doc.add_heading("3. 小程序功能", 1)
    add_table(doc,["模块","已实现内容"],[["登录与资料","微信登录；维护头像和昵称"],["植物测评","按后台现有题目作答；保存环境答案；可重新测评"],["植物推荐","显示推荐植物、推荐分数与理由；宠物安全条件执行强制过滤；推荐数量读取持久化参数"],["收藏与植物","收藏/取消收藏推荐；将推荐加入“我的植物”；新增、查看和归档植物"],["养护任务","查看任务；完成、延期或跳过；可生成个性化养护计划"],["提醒设置","维护提醒开关和时间；配合微信订阅消息授权"],["AI 助手","创建会话、连续问答、查看历史；优先调用千问，未命中时使用 FAQ 回答"]],[1900,7460])
    doc.add_heading("4. 管理后台功能", 1)
    add_table(doc,["模块","已实现内容"],[["数据概览","展示用户、植物、测评和 AI 会话等数量统计"],["用户管理","按昵称查询用户；查看基本资料、测评答案、推荐结果和 AI 会话"],["植物知识库","查询、创建、编辑、发布、归档和删除植物资料"],["测评题目管理","维护现有题目名称、选项名称、显示顺序和题目权重；题目及选项代码保持不变"],["推荐算法参数","维护全部已接入评分项、推荐数量；恢复默认值；按模拟答案查看得分明细与排除原因"],["AI 聊天记录","按昵称和回答来源查询；查看完整消息顺序与来源；删除无效或测试会话"]],[1900,7460])
    doc.add_heading("5. 核心业务规则", 1)
    bullets(doc,["推荐总分由各题匹配分按题目权重汇总，并限制在系统设定的分数范围内。","所有题目权重之和必须等于 1；保存时由管理端与后端共同校验。","宠物安全为强制过滤条件，不作为普通加减分参数。","推荐参数、题目权重和推荐数量保存到数据库，小程序与模拟试算读取同一份配置。","管理员可查看或删除 AI 会话，但不能修改已经生成的问答内容。"])
    doc.add_heading("6. 验收要点", 1)
    bullets(doc,["修改推荐数量后，小程序文案和推荐结果数量同步变化。","修改匹配参数后，模拟试算与小程序推荐采用新参数。","题目权重不等于 1 时无法保存，并提示当前合计值。","删除 AI 会话后列表和详情均不可再访问。","重启后端后，题目、参数、会话和用户数据保持不变。"])
    save(doc,"PlantMate_需求说明书.docx")


def build_ui():
    doc = base_doc("PlantMate UI_UX设计说明书", "当前小程序与管理后台页面结构及交互规范")
    doc.add_heading("1. 设计目标",1); bullets(doc,["以绿色植物主题建立统一识别。","高频操作入口清晰，表格与表单保持简洁。","相同状态使用统一颜色、提示和确认方式。"])
    doc.add_heading("2. 小程序页面结构",1)
    add_table(doc,["页面组","主要页面与交互"],[["首页","测评入口、重新测评提示、推荐摘要和常用功能入口"],["测评与推荐","逐题选择答案；提交后展示推荐卡片、分数、理由、收藏和加入植物"],["我的植物","植物列表、详情、新增、归档、养护计划和任务操作"],["AI 助手","会话目录、消息流、输入区、来源呈现和历史会话"],["个人中心","头像昵称、提醒设置、收藏记录及相关入口"]],[2100,7260])
    doc.add_heading("3. 管理后台导航",1)
    add_table(doc,["一级目录","页面"],[["数据概览","核心数量卡片"],["用户管理","用户列表与详情"],["植物知识库","植物列表与编辑"],["测评题目管理","题目、选项、顺序和权重"],["推荐算法","参数设置；模拟测试子目录"],["AI 助手","聊天记录列表与详情"]],[2400,6960])
    doc.add_heading("4. 管理后台版式",1); bullets(doc,["左侧固定导航使用图标和文字；当前目录使用主题色高亮。","顶部栏显示 PlantMate 管理后台、浅绿色背景和退出入口；浏览器标题与图标显示 PlantMate。","内容区以卡片承载查询条件、表格与基础设置，卡片使用圆角和轻阴影。","列表优先单行展示；题目名称列控制宽度，把空间留给选项和操作。","推荐参数按题目/条件折叠分组，直接显示判断条件、参数名称和可编辑数值。"])
    doc.add_heading("5. 交互规范",1)
    add_table(doc,["场景","规范"],[["查询","输入条件后点击查询；支持清空条件恢复全部数据"],["保存","校验通过后提交；成功提示并重新读取后端数据"],["删除","仅对聊天记录、允许删除的植物等操作弹出简短确认"],["空数据","显示明确空状态，不保留空白表格"],["加载与错误","请求期间显示加载状态；失败时显示可理解的错误提示"]],[2100,7260])
    doc.add_heading("6. 显示规则",1); bullets(doc,["分数输入框只显示可编辑数值，不重复显示彩色分数标签。","状态标签只用于来源、发布状态等必要信息。","长文本在列表中省略，在详情或编辑弹窗中完整显示。"])
    save(doc,"PlantMate_UI_UX设计说明书.docx")


def build_db():
    doc = base_doc("PlantMate 数据库设计说明书", "与当前 SQLAlchemy 模型和业务持久化对应的数据说明")
    doc.add_heading("1. 数据库概况",1); doc.add_paragraph("系统使用 MySQL，初始化文件为 database/plantmate_complete.sql。后端通过 SQLAlchemy 访问数据。下表仅列出当前功能实际使用的数据。")
    doc.add_heading("2. 核心数据表",1)
    add_table(doc,["表名","用途"],[["users","小程序用户账号、openid、昵称、头像"],["admin_users","管理后台登录账号"],["plant_species","植物知识与推荐属性"],["user_plants","用户已添加植物"],["personalized_care_plans","个性化养护计划"],["care_tasks","浇水等养护任务及状态"],["questionnaire_questions","题目、代码、顺序、权重"],["questionnaire_options","题目选项、代码和顺序"],["user_environment_answers","用户测评答案"],["recommendation_algorithm_config","匹配参数、推荐数量和默认配置"],["recommendation_profiles","推荐计算形成的用户画像/结果数据"],["saved_recommendations","用户收藏的推荐植物"],["plant_recommendation_cards","推荐卡片展示数据"],["notification_settings","用户提醒开关与时间"],["ai_conversations","AI 会话标题、用户及会话来源"],["ai_conversation_messages","用户提问、AI 回答、顺序及回答来源"]],[3300,6060])
    doc.add_heading("3. 主要关系",1); bullets(doc,["users 与 user_plants、care_tasks、notification_settings、ai_conversations 为一对多或一对一关系。","plant_species 被 user_plants、saved_recommendations 和推荐卡片引用。","questionnaire_questions 与 questionnaire_options 为一对多关系。","ai_conversations 与 ai_conversation_messages 为一对多关系，消息按顺序字段展示。","recommendation_algorithm_config 由管理端维护，推荐接口和模拟测试共同读取。"])
    doc.add_heading("4. 关键字段",1)
    add_table(doc,["数据对象","关键字段"],[["题目","id、code、title、display_order、weight"],["选项","id、question_id、code、name、display_order"],["算法参数","config_key、config_value、value_type、group_name、description"],["AI 会话","id、user_id、title、answer_source"],["AI 消息","conversation_id、role、content、answer_source、sequence"],["提醒设置","user_id、enabled、remind_time、subscription_status"]],[2200,7160])
    doc.add_heading("5. 持久化约束",1); bullets(doc,["题目代码和选项代码作为算法映射标识，管理端不修改。","题目权重保存前校验合计为 1。","推荐数量与各匹配参数采用数据库配置；恢复默认操作会写回默认值。","删除 AI 会话时同步删除所属消息，避免孤立记录。","数据库最终交付可在 Navicat 中导出结构和数据，并覆盖为 database/plantmate_complete.sql。"])
    doc.add_heading("6. Navicat 导出",1); numbers(doc,["选择 PlantMate 数据库，执行“转储 SQL 文件 → 结构和数据”。","确认勾选表结构、数据、主键、自增值和字符集。","导出文件命名为 plantmate_complete.sql。","用新建空数据库导入一次，确认表和基础数据可正常恢复。"])
    save(doc,"PlantMate_数据库设计说明书.docx")


def build_tech():
    doc = base_doc("PlantMate 技术选型与实施说明", "当前工程框架、目录和二次开发入口")
    doc.add_heading("1. 技术框架",1)
    add_table(doc,["部分","技术"],[["微信小程序","原生微信小程序 + TypeScript"],["管理后台","Vue 3 + TypeScript + Vite + Element Plus + Axios + Vue Router"],["后端","Python + FastAPI + SQLAlchemy + APScheduler + HTTPX"],["数据库","MySQL"],["AI 服务","通义千问接口 + 本地 FAQ 回退"]],[2200,7160])
    doc.add_heading("2. 项目目录",1)
    add_table(doc,["目录","职责"],[["admin-web","管理后台页面、路由和接口调用"],["backend","接口、模型、推荐算法、AI 与定时任务"],["database","完整数据库初始化 SQL"],["miniprogram","小程序页面、组件、请求封装和配置"],["scripts","Windows 启动和停止脚本"],["doc","Word 交付文档"],["materials","演示与植物资料"]],[2200,7160])
    doc.add_heading("3. 运行关系",1); bullets(doc,["小程序和管理后台通过 HTTP 调用 FastAPI；后端读写 MySQL。","管理后台开发地址为 http://127.0.0.1:5174，后端为 http://127.0.0.1:8100。","推荐算法参数统一存储在数据库，管理端、模拟测试和小程序共用。","AI 对话写入会话及消息表，管理后台仅查看和删除。"])
    doc.add_heading("4. 二次开发入口",1)
    add_table(doc,["需求","主要位置"],[["新增管理页面","admin-web/src/views 与路由配置"],["调整推荐算法","backend 推荐服务与推荐参数接口"],["扩展数据表","backend 数据模型及 database/plantmate_complete.sql"],["修改小程序页面","miniprogram/pages、组件及请求配置"],["调整 AI 问答","backend AI 服务、FAQ 与会话接口"]],[2400,6960])
    doc.add_heading("5. 开发约定",1); bullets(doc,["管理端统一使用 npm 安装和运行。","题目/选项代码修改需同步算法映射，不在普通内容编辑中修改。","数据库字段变化后同步更新模型、接口、SQL 文件和本说明。","接口返回结构和字段名变更时同步修改管理端与小程序调用。"])
    save(doc,"PlantMate_技术选型与实施说明.docx")


def build_deploy():
    doc = base_doc("PlantMate 部署教程", "Windows 本地复现与日常启动步骤")
    doc.add_heading("1. 准备软件",1); bullets(doc,["MySQL 8.x 与 Navicat（或其他 MySQL 客户端）","Python 3.10 及以上","Node.js 18 及以上与 npm","微信开发者工具"])
    doc.add_heading("2. 导入数据库",1); numbers(doc,["在 MySQL 中创建 plantmate 数据库，字符集选择 utf8mb4。","在 Navicat 中打开数据库并运行 database/plantmate_complete.sql。","确认数据表和管理员基础数据已经导入。"])
    doc.add_heading("3. 配置后端",1); doc.add_paragraph("项目保留 .env 配置文件。复制项目后，使用自己的信息替换其中数据库账号、密码、微信 AppID/AppSecret 和千问 API Key；不要删除字段。")
    add_table(doc,["配置","填写内容"],[["DATABASE_URL","自己的 MySQL 用户、密码、地址和 plantmate 数据库名"],["WECHAT_APP_ID / WECHAT_APP_SECRET","自己的微信小程序 AppID 与 AppSecret"],["DASHSCOPE_API_KEY","自己的通义千问 API Key；未配置时可使用 FAQ 回答"],["HOST / PORT","本地默认 127.0.0.1 / 8100"]],[3000,6360])
    doc.add_heading("4. 首次启动后端",1); numbers(doc,["在项目根目录打开 PowerShell。","执行：python -m venv .venv","执行：.venv\\Scripts\\Activate.ps1","执行：pip install -r backend\\requirements.txt","执行：python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8100"]); doc.add_paragraph("启动后访问：http://127.0.0.1:8100/docs")
    doc.add_heading("5. 首次启动管理后台",1); numbers(doc,["新开 PowerShell，进入 admin-web。","执行：npm install","执行：npm run dev"]); bullets(doc,["管理后台：http://127.0.0.1:5174","登录账号：admin","登录密码：PlantMate123!"])
    doc.add_heading("6. 导入微信小程序",1); numbers(doc,["在微信开发者工具中选择“导入项目”，目录选择 miniprogram。","在 miniprogram/project.config.json 中把 appid 替换成自己的小程序 AppID；本机私有设置可写入 project.private.config.json。","在小程序请求配置文件中把 API 基地址改为 http://127.0.0.1:8100；真机调试时改为电脑局域网 IP 或已部署的 HTTPS 地址。","确认 .env 中的 WECHAT_APP_ID 与小程序项目 AppID 一致，然后编译运行。"])
    doc.add_heading("7. 下次启动",1); bullets(doc,["先启动 MySQL。","后端：激活 .venv 后执行 uvicorn 启动命令。","管理端：进入 admin-web 后执行 npm run dev。","小程序：用微信开发者工具打开 miniprogram 并编译。"])
    doc.add_heading("8. 常用检查",1); add_table(doc,["现象","检查项"],[["后端无法连接数据库","核对 MySQL 是否启动及 .env 中 DATABASE_URL"],["管理端无数据","确认 8100 端口后端已启动"],["小程序请求失败","核对 API 基地址和后端端口；真机不能使用 127.0.0.1"],["微信登录失败","核对项目 AppID 与 .env 中微信配置是否一致"]],[3000,6360])
    save(doc,"PlantMate_部署教程.docx")


if __name__ == "__main__":
    build_prd(); build_ui(); build_db(); build_tech(); build_deploy()
