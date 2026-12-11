# 02 · 接口契约

> 前后端接口的唯一标准。字段名、信封、事件、错误码均以本文为准。

## 一、统一响应信封

所有 `/api/method/erpnext_ai.api.*` 端点返回：

```json
{ "ok": true, "data": { ... }, "error": null }
```

- `ok`：布尔，请求是否成功。
- `data`：成功时的业务数据（失败为 null）。
- `error`：失败时为 `{ "code": "...", "message": "..." }`，成功为 null。

## 二、字段命名约定

| 字段 | 含义 |
|---|---|
| `conversation_id` | 会话名 |
| `message_id` | 消息名 |
| `task_id` | 任务名 |
| `reply` | 智能体回复文本 |
| `tasks` | 本轮任务列表 |
| `tool_calls` | 本轮工具调用日志 |

## 三、SSE 事件契约（`agent.run_stream`）

事件流：`plan → tool_call → tool_result → token → done`，异常时 `error`，高危工具 `approval_required`。

| 事件 | data 字段 |
|---|---|
| `plan` | `{ tasks: [{ title }] }` |
| `tool_call` | `{ task_id, tool, args }` |
| `tool_result` | `{ task_id, tool, result }` |
| `approval_required` | `{ task_id, tool, reason }` |
| `token` | `{ text }` |
| `done` | `{ message_id, usage, latency_ms }` |
| `error` | `{ code, message }` |

## 四、错误码

| code | 含义 |
|---|---|
| `CONV_NOT_FOUND` | 会话不存在 |
| `TASK_NOT_FOUND` | 任务不存在 |
| `MEM_NOT_FOUND` | 记忆不存在 |
| `PROFILE_INVALID` | 智能体配置不存在 |
| `INVALID` | 参数缺失 |
| `LLM_ERROR` | 大模型调用失败 |
| `APPROVAL_REQUIRED` | 工具需人工审批 |
| `TOOL_NOT_ALLOWED` | 工具不在白名单/已禁用 |
| `TOOL_ERROR` | 工具执行异常 |
| `INTERNAL` | 未预期异常 |

## 五、鉴权

- 端点用 `@frappe.whitelist()`，需登录，走 Frappe 权限系统。
- 按会话/任务/记忆的资源，一律先做归属校验（`_security.py`），非拥有者且非 System Manager 抛 `PermissionError`。
