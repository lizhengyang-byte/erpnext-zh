# erpnext-ai · AI 工具全览手册

> **版本**：v2.0　|　**日期**：2026-12-12　|　**定位**：AI 智能体 28 个内置工具的**完整能力地图**
> **配套**：[产品介绍书](产品介绍书.md)（定位与架构）· [产品演示手册](产品演示手册.md)（可照读演示脚本）· 代码 `apps/erpnext_ai/tools/`

---

## 一、一句话总览

智能体不是「聊天机器人」，而是**能真正操作 ERP 的工具执行器**。它内置 **28 个工具**，覆盖**七大类**，
从查数据、建单据、跑报表，到审批工作流、生产排产、对接外部系统，全部通过**自然语言**触发。

```
你的一句话
    │  智能体：理解 → 规划 → 选工具 → 执行 → 汇报
    ▼
┌──────────────────────────────────────────────────────────────┐
│  28 个内置工具（7 大类，17 只读 / 11 高危需审批）              │
│                                                              │
│  🧭 system(5)    📄 doc_crud(7)   📊 report(3)               │
│  🔍 search(2)    ⚙️ workflow(2)   🏭 production_plan(7)      │
│  🔗 integration(2)                                          │
└──────────────────────────────────────────────────────────────┘
```

---

## 二、工具分类地图（Mermaid）

```mermaid
flowchart TB
    A["AI 智能体<br/>28 个工具"] --> B["🧭 系统信息<br/>system（5 只读）"]
    A --> C["📄 单据操作<br/>doc_crud（7）"]
    A --> D["📊 报表查询<br/>report（3）"]
    A --> E["🔍 搜索<br/>search（2 只读）"]
    A --> F["⚙️ 工作流<br/>workflow（2 高危）"]
    A --> G["🏭 生产排产<br/>production_plan（7）"]
    A --> H["🔗 外部对接<br/>integration（2）"]

    B --> B1["whoami / site_info /<br/>list_modules / list_doctypes /<br/>get_doctype_schema"]
    C --> C1["get·list（只读）<br/>create·update·delete·<br/>submit·cancel（高危）"]
    D --> D1["run·count（只读）<br/>sql（高危，参数化）"]
    E --> E1["global（跨表搜索）<br/>doc（字段搜索）"]
    F --> F1["apply（动作）<br/>set_state（状态）"]
    G --> G1["list·get·list_work_orders·<br/>get_work_order·capacity（只读）<br/>make_work_order·schedule（高危）"]
    H --> H1["list_endpoints（只读）<br/>http_call（高危，白名单）"]

    style A fill:#2b6cb0,color:#fff
    style C1 fill:#c53030,color:#fff
    style D1 fill:#c53030,color:#fff
    style F fill:#c53030,color:#fff
    style F1 fill:#c53030,color:#fff
    style G1 fill:#c53030,color:#fff
    style H1 fill:#c53030,color:#fff
```

> 🔴 红色 = 含高危写操作；🟢 其余为只读。**风险分级决定「是否要人工审批」**（见第四节）。

---

## 三、风险分级与审批机制

| 风险 | 数量 | 定义 | 行为 |
|---|---|---|---|
| 🟢 **low（只读）** | 17 | 只查询、不改变数据 | 智能体直接执行，无需审批 |
| 🔴 **high（写/高危）** | 11 | 新建/修改/删除/提交/工作流/SQL/排程/外部调用 | **必须先人工审批**，批准后才真正执行 |

**审批流（Mermaid）：**

```mermaid
sequenceDiagram
    participant U as 用户
    participant A as 智能体
    participant T as 工具注册表
    participant P as 审批端点

    U->>A: 一句话指令（如：把工单重排产）
    A->>T: 调用 production_plan.schedule
    T-->>A: ⛔ ApprovalRequired（高危）
    A->>A: 生成「待审批任务」pending_approval
    A-->>U: 汇报：需要人工审批
    U->>P: approve(task_id, approved=true)
    P->>T: 重放执行（auto_approve）
    T-->>P: 执行结果
    P-->>U: 返回结果 + 产能冲突报告
```

> 未批准前，**数据不会被修改**——这是「让 AI 干活，但风险操作必须人点头」的底线。

---

## 四、智能体执行循环（Agent Loop）

```mermaid
flowchart LR
    START["💬 用户一句话"] --> CTX["组装上下文<br/>系统提示+记忆+历史+28 工具 schema"]
    CTX --> LLM["🧠 大模型推理<br/>决定：调不调工具、调哪个、参数"]
    LLM -->|无工具调用| ANS["直接出最终答复"]
    LLM -->|有工具调用| LOOP["执行循环（最多 8 轮）"]
    LOOP --> T1["1. 落任务到规划树 AI Task"]
    T1 --> T2["2. 白名单 + 风险/审批校验"]
    T2 --> T3["3. 以当前用户身份执行工具"]
    T3 --> T4["4. 结果回填大模型继续推理"]
    T4 --> LLM
    ANS --> LOG["📝 全程写 AI Run Log（可审计）"]
    LOOP --> LOG
    LOG --> OUT["📤 流式推送前端 + 写入会话历史"]
```

---

## 五、28 个工具逐个详解

> 工具名在对外（OpenAI function calling）时点号转下划线，如 `doc_crud.get` → `doc_crud_get`。

### 5.1 🧭 系统信息 `system`（5 个 · 全部只读）

| 工具 | 作用 | 示例输入 → 输出节选 |
|---|---|---|
| `system.whoami` | 当前登录用户与角色权限 | `{}` → `{user:"Administrator", roles:[...48 个角色]}` |
| `system.site_info` | 站点名 / 版本 / 时区 | `{}` → `{site:"frontend", version:"v16.65.0"}` |
| `system.list_modules` | 模块清单 + 各模块 DocType 数 | `{}` → 35 个模块（Accounts 191、Core 108、Stock 77…） |
| `system.list_doctypes` | 列出 DocType（可按模块过滤） | `{module:"Manufacturing"}` → BOM、Work Order… |
| `system.get_doctype_schema` | 读取某 DocType 字段结构 | `{doctype:"Work Order"}` → 91 个字段（company、production_item…） |

> 💡 **关键能力**：智能体靠 `get_doctype_schema` 才知道「能查/能写哪些字段、哪些必填」，
> **不用人工喂文档**，这是它能「举一反三」操作任意单据的基础。

### 5.2 📄 单据操作 `doc_crud`（7 个 · 2 只读 / 5 高危）

| 工具 | 作用 | 风险 | 示例 |
|---|---|---|---|
| `doc_crud.get` | 读取单个单据（可选 `fields` 只取指定字段） | 🟢 low | `{doctype:"Item", name:"FG-GEAR-001"}` → 物料完整字段 |
| `doc_crud.list` | 查询单据列表（支持 filters/fields/分页/排序） | 🟢 low | `{doctype:"Item"}` → 2 条物料 |
| `doc_crud.create` | 新建单据 | 🔴 high | `{doctype:"Sales Order", values:{...}}` → `{name}` |
| `doc_crud.update` | 更新单据字段 | 🔴 high | `{doctype, name, values}` |
| `doc_crud.delete` | 删除单据 | 🔴 high | `{doctype, name}` |
| `doc_crud.submit` | 提交单据 | 🔴 high | `{doctype, name}` → `{docstatus:1}` |
| `doc_crud.cancel` | 取消单据 | 🔴 high | `{doctype, name}` → `{docstatus:2}` |

> 🛡️ **敏感 DocType 黑名单**：即使审批通过，也**禁止**对 `User / Role / User Permission /
> OAuth Client / OAuth Bearer Token / API Secret / System Settings / Installed Application /
> DocType / Custom Field / Module Def / Server Script / Client Script / Webhook /
> Scheduled Job Type` 执行任何写操作——防 LLM 被注入后篡改用户、角色、密钥。

### 5.3 📊 报表查询 `report`（3 个 · 2 只读 / 1 高危 SQL）

| 工具 | 作用 | 风险 | 示例 |
|---|---|---|---|
| `report.run` | 运行标准/脚本报表 | 🟢 low | 返回 `columns` + `result`（超 500 行截断保护） |
| `report.count` | 统计单据数量 | 🟢 low | `{doctype:"Work Order"}` → `{count:5}` |
| `report.sql` | 只读 SELECT SQL（强约束） | 🔴 high | `SELECT ... FROM tabWork Order GROUP BY ...` → 5 件齿轮 |

> 🛡️ **SQL 强约束**：仅允许单条 `SELECT`；禁止 `; -- /* */ insert update delete drop alter
> truncate create grant revoke into outfile load_file information_schema`；强制参数化；上限 500 行。

### 5.4 🔍 搜索 `search`（2 个 · 全部只读）

| 工具 | 作用 | 示例 |
|---|---|---|
| `search.global` | 跨 DocType 按名称/标题模糊搜索 | `{term:"齿轮"}` → `Item FG-GEAR-001 精密齿轮成品` |
| `search.doc` | 按某字段模糊搜索 | `{doctype:"Item", field:"item_name", value:"齿轮"}` → `FG-GEAR-001` |

### 5.5 ⚙️ 工作流 `workflow`（2 个 · 全部高危）

| 工具 | 作用 | 风险 |
|---|---|---|
| `workflow.apply` | 对单据应用工作流动作（Approve/Reject 等） | 🔴 high |
| `workflow.set_state` | 直接设置 `workflow_state` | 🔴 high |

### 5.6 🏭 生产排产 `production_plan`（7 个 · 5 只读 / 2 高危）——差异化亮点

| 工具 | 作用 | 风险 | 示例 |
|---|---|---|---|
| `production_plan.list` | 生产计划列表 | 🟢 low | → 5 张计划（In Process） |
| `production_plan.get` | 计划详情（待制造清单 po_items） | 🟢 low | → 物料/BOM/计划数/已产数 |
| `production_plan.list_work_orders` | 工单列表（支持查草稿 `docstatus=0`） | 🟢 low | → 5 张工单，按交期升序 |
| `production_plan.get_work_order` | 工单 + 工序明细 | 🟢 low | → 2 道工序、计划起止 |
| `production_plan.workstation_capacity` | 工作中心产能（Job Capacity） | 🟢 low | → CNC-01 产能 2、ASM-01 产能 2 |
| `production_plan.make_work_order` | 从生产计划生成工单 | 🔴 high | 反查返回工单列表 |
| `production_plan.schedule` | 工序级排程（倒排/正排 + 产能约束） | 🔴 high | 写回计划时间 + 报告产能冲突 |

> 🏆 **这是 ERPNext 原生没有的能力**：ERPNext 只有「生产计划→工单」的粗粒度排产，
> erpnext-ai 在其上补了**工序级自动排程**——交期倒排/正排 + 工作站产能冲突检测，
> 并如实报告冲突（第 3 张工单超载时不静默排错）。

### 5.7 🔗 外部对接 `integration`（2 个 · 1 只读 / 1 高危）

| 工具 | 作用 | 风险 | 示例 |
|---|---|---|---|
| `integration.list_endpoints` | 列已启用外部端点（不含密钥） | 🟢 low | → `fix-ping`、`fix-bearer` |
| `integration.http_call` | 调用白名单端点（GET/POST/PUT + HMAC/Bearer/自定义头） | 🔴 high | `{endpoint:"fix-ping"}` → `{status_code:200, body:{message:"pong"}}` |

> 🛡️ **防 SSRF**：智能体只能调**管理员预配置的端点名**，不能任意指定 URL；签名密钥用
> Frappe Password 字段加密。

---

## 六、安全模型一览（Mermaid）

```mermaid
flowchart TB
    IN["智能体请求调用工具"] --> W["白名单校验<br/>（AI Tool Registry）"]
    W -->|不在白名单/已禁用| REJ["❌ ToolNotAllowed"]
    W -->|在白名单| R["风险/审批校验"]
    R -->|low 只读| EXE["✅ 直接执行"]
    R -->|high 高危| AP["⏸ 待人工审批<br/>（pending_approval）"]
    AP --> OK["用户 approve=true"]
    OK --> EXE
    EXE --> BL["敏感 DocType 黑名单<br/>+ 当前用户权限约束"]
    BL --> LOG["📝 全程写 AI Run Log"]
```

---

## 七、真实数据演示（齿轮制造场景）

配套演示数据（可由 `bench execute erpnext_ai.setup.seed_demo_data` 一键生成）：

| 数据 | 内容 |
|---|---|
| 物料 | `FG-GEAR-001` 精密齿轮成品、`RM-ALUM-001` 铝板原材料 |
| BOM | `BOM-FG-GEAR-001-001`（含 2 道工序路由） |
| 工作中心 | `CNC-01`（CNC 加工，产能 2）、`ASM-01`（装配，产能 2） |
| 生产计划 | `MFG-PP-2026-00001` ~ `00005`（各 10 件，In Process） |
| 生产工单 | `MFG-WO-2026-00001` ~ `00005`（物料 FG-GEAR-001，数量 10） |

**典型一句话演示**（智能体自动选择工具）：

| 你说的话 | 智能体自动调用 |
|---|---|
| 「当前登录用户是谁」 | `system.whoami` |
| 「帮我查齿轮物料信息」 | `doc_crud.get` + `search.global` |
| 「现在有多少张工单」 | `report.count` / `production_plan.list_work_orders` |
| 「把工单按交期倒排重排产」 | `production_plan.schedule`（**触发审批**） |
| 「查一下这个 SQL 统计」 | `report.sql`（参数化 + 注入防护） |

---

## 八、快速验证（自动化测试）

已内置 35 项自动化测试，一键跑通全部工具与安全模型：

```bash
bench --site <site> set-config allow_tests true
bench --site <site> run-tests --app erpnext_ai
# Ran 35 tests in ~7s — OK（覆盖注册表/只读工具/安全/CRUD/规划/记忆/API/审批/LLM 循环）
```

---

*本手册工具清单、风险分级、示例输入输出均来自 `apps/erpnext_ai/tools/` 源码与真实部署环境，可复现。*
