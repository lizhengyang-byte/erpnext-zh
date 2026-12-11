# erpnext-ai

在 erpnext-zh（Frappe/ERPNext）中嵌入一个 **AI 智能体**（Frappe 原生 App），
通过可配置的 OpenAI 兼容 API 接入大模型，对整个 ERP 做 AI 自动化管理。

## 功能

- 大模型接入（OpenAI Chat Completions 兼容，`base_url` + `api_key` + `model` 可配）
- 工具调用（function calling）：单据增删改查、报表、工作流、搜索、系统信息
- 上下文 / 长期记忆 / 任务规划树 / 运行日志 数据层
- 对外 REST API（统一响应信封）

## 目录结构

```
erpnext_ai/
├── hooks.py
├── modules.txt / patches.txt
├── config/desktop.py
├── erpnext_ai/ai/doctype/  # 8 个 DocType + 1 个子表
├── erpnext_ai/core/        # llm_client / tool_registry / planner / memory / agent_loop
├── erpnext_ai/tools/       # doc_crud / report / workflow / search / system / production / integration
└── erpnext_ai/api/         # conversation / agent / task / log / config / memory / digital_human
```

## DocType 数据模型

| DocType | 说明 |
|---------|------|
| AI Agent Profile | 智能体配置（大模型参数、系统提示词、工具白名单） |
| AI Conversation | 会话 |
| AI Message | 消息（含 tool_calls） |
| AI Task | 规划树节点 |
| AI Memory | 长期记忆 |
| AI Tool Registry | 工具注册/白名单 |
| AI Run Log | 运行日志 |
| AI Tool Whitelist Item | 工具白名单子表 |
| AI Integration Endpoint | 外部系统端点白名单（对接用） |

## 安装

```bash
# 在 bench 目录
bench get-app erpnext_ai <repo-url>
bench --site <site> install-app erpnext_ai
```

安装后，若站点是 `bench new-site --install-app erpnext` 建的「裸站」（无 Company/财年/科目表），
需要补跑建站 + 创建演示账号（幂等，可重复执行）：

```bash
# 一键完成 ERPNext 建站（Setup Wizard + 建站标记 + 公司默认仓库 + 默认语言设为简体中文）
bench --site <site> execute erpnext_ai.setup.complete_setup

# 创建拥有全部权限的演示账号（默认 demo@example.com / Demo@1234）
bench --site <site> execute erpnext_ai.setup.create_demo_user

# （可选）准备演示数据：创建 default 智能体配置 + 把 28 个工具同步进注册表
bench --site <site> execute erpnext_ai.setup.seed_demo_data
```

然后到 `AI Agent Profile` 新建配置（填 base_url / api_key / model），即可通过 API 调用。

## 演示账号（客户演示用）

| 项 | 值 |
|---|---|
| 登录账号 | `demo@example.com` |
| 登录密码 | `Demo@1234` |
| 角色 | `System Manager`（全部权限） |

> 由 `bench execute erpnext_ai.setup.create_demo_user` 创建；如需更换账号/密码，直接改命令参数即可。

## API 示例

统一 Base path：`/api/method/erpnext_ai.api.*`

```bash
# 创建会话
curl -X POST http://<site>/api/method/erpnext_ai.api.conversation.create \
  -H "Authorization: token <api_key>:<api_secret>" \
  -H "Content-Type: application/json" \
  -d '{"agent_profile": "default", "title": "测试"}'

# 发送消息（非流式闭环）
curl -X POST http://<site>/api/method/erpnext_ai.api.agent.run \
  -H "Authorization: token <api_key>:<api_secret>" \
  -H "Content-Type: application/json" \
  -d '{"conversation_id": "CONV-00001", "message": "列出今天到期的销售订单"}'
```

响应信封：

```json
{ "message": { "ok": true, "data": { "message_id": "...", "reply": "...", "tasks": [], "tool_calls": [] }, "error": null } }
```

> ⚠️ 注意：`erpnext_ai.api.*` 统一返回 `{ok, data, error}`，但 Frappe 的 `/api/method/*` 会再包一层
> `{"message": ...}`。客户端取值用 `body.message.ok` / `body.message.data` / `body.message.error`，
> 而不是 `body.ok`（见测试报告 P7）。

## 安全

- 工具以当前登录用户身份执行，受 Frappe 权限系统约束；
- 高危写操作（doc_crud 写 / workflow）标记 `risk_level: high`，需人工审批；
- 密钥用 Frappe `Password` 字段加密存储；
- 全程写 `ai_run_log` 可回溯。

## 说明

- SSE 流式（`agent.run_stream`）已真机验证：事件流 `plan` / `tool_call` / `tool_result` / `token` / `done` 完整、中文正常（火山方舟 Coding Plan 实测）；前端未接入；
- 数字人配置返回默认占位（`default.model3.json` 待补），后续阶段接入；
- 记忆检索当前用文本匹配 + importance 排序，`embedding` 字段预留向量化能力；
- **生产排产前置**（测试报告 P8）：让智能体跑通「生产计划 → 工单 → 排程」，主数据需满足——BOM 已提交且开启 `with_operations`、BOM 物料/原材料指定 `source_warehouse`（或物料「Item Default」默认仓库）、公司已设 `default_wip_warehouse` 等默认仓库。`erpnext_ai.setup.complete_setup` 已自动补齐公司默认仓库。

## 文档导航

| 文档 | 内容 |
| --- | --- |
| [整体架构](docs/01-architecture.md) | App 结构、DocType、上下文/记忆/规划、模型接入、集成策略 |
| [接口契约](docs/02-api-contract.md) | 前后端接口唯一标准 |
| [API 文档](docs/03-api.md) | 各端点真实签名/参数/返回 + 实现状态 |
| [安装部署](docs/04-deployment.md) | 前置要求、安装、前端构建、模型配置、FAQ |
| [使用说明](docs/05-usage.md) | 业务用户/管理员操作指南 |
| [策划文案](docs/06-marketing.md) | 项目定位与推广素材 |

> 产品级文档见 [docs/zh/erpnext-ai/](../../docs/zh/erpnext-ai/)（产品介绍书、推进路线图）。

## 内置工具一览

| 工具前缀 | 能力 | 风险 |
| --- | --- | --- |
| `doc_crud` | 单据 get/list/create/update/delete/submit/cancel | 读 low / 写 high |
| `report` | 报表运行、计数、只读 SQL | low |
| `workflow` | 工作流动作、状态设置 | high |
| `search` | 全局搜索、字段模糊搜索 | low |
| `system` | 当前用户、DocType 列表/字段结构、模块清单、站点信息 | low |
| `production_plan` | 生产计划、工单、工作中心产能、工序排程 | 读 low / 写 high |
| `integration` | 外部端点白名单、HTTP 调用（HMAC 签名 / Bearer Token / 自定义头） | 读 low / 写 high |

完整工具清单与参数见 `docs/03-api.md` 第 8 节。
