# 01 · 整体架构

> 适用版本：erpnext-ai 0.1.0　|　关联代码：`apps/erpnext_ai/`

## 一、定位

`erpnext-ai` 是一个 **Frappe 原生 App**，安装到 ERPNext 后，通过可配置的 OpenAI 兼容接口接入大模型，实现「自然语言 → 规划 → 调用 ERP 工具 → 汇报」的闭环。不改 ERPNext 源码，独立安装、独立升级。

## 二、分层架构

```
┌──────────────────────────────────────────────┐
│  前端（Vue3 + frappe-ui）                     │
│  ChatView / TaskView / LogView / DigitalHuman  │
└──────────────────────┬───────────────────────┘
                       │ /api/method/erpnext_ai.api.*
┌──────────────────────▼───────────────────────┐
│  API 层（api/）                               │
│  conversation · agent · task · log · config   │
│  memory · digital_human · _security           │
└──────────────────────┬───────────────────────┘
┌──────────────────────▼───────────────────────┐
│  核心层（core/）                              │
│  agent_loop · llm_client · tool_registry      │
│  planner · memory                             │
└──────────────────────┬───────────────────────┘
┌──────────────────────▼───────────────────────┐
│  工具层（tools/）                             │
│  doc_crud · report · workflow · search        │
│  system · production · integration            │
└──────────────────────┬───────────────────────┘
┌──────────────────────▼───────────────────────┐
│  数据层（ai/doctype/，9 个 DocType）          │
└──────────────────────────────────────────────┘
```

## 三、目录结构

```
erpnext_ai/
├── hooks.py                     # App 注册、前端资源挂载
├── modules.txt / patches.txt
├── config/desktop.py            # Desk 桌面入口
├── ai/doctype/                  # 8 主 DocType + 1 子表
├── core/                        # agent_loop / llm_client / tool_registry / planner / memory
├── tools/                       # 7 类 28 个工具
├── api/                         # 14 个 REST 端点（统一信封）
└── frontend/                    # Vue3 面板（构建产物输出到 public/）
```

## 四、DocType 数据模型（9 个）

| DocType | 说明 |
|---|---|
| AI Agent Profile | 智能体配置：大模型参数、系统提示词、工具白名单 |
| AI Conversation | 会话（关联配置与用户） |
| AI Message | 消息（含 tool_calls） |
| AI Task | 规划树节点（parent_task 构成树） |
| AI Memory | 长期记忆（importance 排序） |
| AI Tool Registry | 工具注册/白名单/审批策略 |
| AI Run Log | 运行日志（每次 LLM 调用与工具执行） |
| AI Integration Endpoint | 外部系统端点白名单（对接用） |
| AI Tool Whitelist Item | 工具白名单子表 |

## 五、运行循环（Agent Loop）

`core/agent_loop.py` 的 `AgentRunner`，单轮 `MAX_LOOP=8` 防死循环：

```
组装上下文（system_prompt + 记忆 + 历史 + 用户消息）
  → 调 LLM（tools schema 注入）
  → 无 tool_calls：视为最终答复，落库返回
  → 有 tool_calls：逐个执行（白名单/风险/审批校验）
     → 结果回填 tool 消息，继续下一轮
```

- 非流式 `run()`：返回结构化 dict（reply / tasks / tool_calls）。
- 流式 `run_stream()`：生成器逐事件 yield，事件契约见 02。

## 六、LLM 客户端（`core/llm_client.py`）

- 统一走 Chat Completions 协议（`{base_url}/chat/completions`），兼容 OpenAI / DeepSeek / Moonshot / 通义 / vLLM / Ollama。
- 非流式带重试（`MAX_RETRIES=3`，4xx/5xx 不重试），超时 60s。
- 流式逐 token 回调，解析分片 tool_calls。

## 七、工具注册与调度（`core/tool_registry.py`）

- 7 类 28 个工具，每个暴露 `name / label / description / risk_level / schema / execute`。
- 调度流程：定位 → 白名单校验 → 注册表校验（enabled / requires_approval / risk）→ 高危未审批抛 `ApprovalRequired` → 执行。
- 高危工具挂起后，`api/agent.approve` 以 `auto_approve=True` 重放执行。

## 八、记忆与规划

- **记忆**（`core/memory.py`）：从对话抽取事实，按 `importance` 排序检索；`embedding` 字段预留向量化，当前为文本匹配。
- **规划**（`core/planner.py`）：任务落库 `ai_task`，`parent_task` 构成树，`get_task_tree` 递归读取。

## 九、安全机制

| 项 | 说明 |
|---|---|
| 会话越权防护 | 所有按 conversation_id/task_id 的接口先校验归属 |
| 高危二次审批 | delete/submit/cancel/工作流/SQL/排产/对接挂起审批 |
| 敏感 DocType 黑名单 | 禁止对 User/Role/API Secret 等系统表写操作 |
| SQL 注入防护 | 参数化、禁多语句/写关键字、限行数 |
| 密钥加密 | API Key / 签名密钥用 Password 字段 |
| SSRF 控制 | 对接只能选已配置端点名，不能任意指定 URL |

## 十、集成策略

- **生产排产**（`tools/production.py`）：封装 ERPNext 自带 Production Plan（物料计划），补工序级自动排程（交期倒排/正排 + 工作站产能约束）。
- **外部对接**（`tools/integration.py`）：白名单端点 + HMAC-SHA256 签名。
