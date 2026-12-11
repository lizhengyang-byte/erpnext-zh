# erpnext-ai 前端（Vue 3）

AI 智能体面板与数字人前端，对接后端 `erpnext_ai.api.*`。

## 视图

| 视图 | 文件 | 说明 |
|------|------|------|
| 对话面板 | `src/views/ChatView.vue` | 会话列表（活跃/已归档）+ 消息流，支持 新建/切换/重命名/归档/删除，对接 `conversation.*` + `agent.run`，预留 SSE |
| 任务规划树 | `src/views/TaskView.vue` | 对接 `task.tree/get`，递归树展示 |
| 运行日志 | `src/views/LogView.vue` | 对接 `log.list` |
| 数字人 | `src/views/DigitalHumanView.vue` | 对接 `digital_human.config`，复用对话流，Web Speech 语音 |

## 架构

- `src/api/index.js` — 统一 API 客户端，封装响应信封 `{ok, data, error}`，错误码中文提示（契约 §8）；独立部署时自动获取并携带 CSRF token
- `src/stores/chat.js` — 会话/对话状态（Pinia），含归档/重命名/删除动作
- `src/stores/panel.js` — 任务树/日志/配置/记忆/数字人状态
- `src/components/TaskNode.vue` — 递归任务树节点
- `src/router/index.js` — 面板路由（hash 路由）

## 开发

```bash
npm install
npm run dev       # Vite dev，/api 代理到 http://localhost:8000
npm run build     # 产物输出到 ../public/erpnext_ai/
```

## 部署

构建产物 `../public/erpnext_ai/` 通过 Frappe 静态资源机制挂载到 `/assets/erpnext_ai/erpnext_ai/`，
并由自定义 Desk 页面「AI 智能体」（路由 `/app/ai-agent`，见 `ai/page/ai_agent/ai_agent.js`）
以 iframe 内嵌到 Desk 侧边栏。

## 对接约定

- 所有请求走 `/api/method/erpnext_ai.api.*`，优先 `frappe.call`，独立构建回退 `fetch`。
- 响应统一信封 `{ok, data, error}`；错误码见 `docs/02-api-contract.md` §8。
- 字段名严格对齐契约（`conversation_id` / `message_id` / `reply` / `tasks` / `tool_calls`）。
