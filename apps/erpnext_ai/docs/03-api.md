# 03 · API 文档

> 各端点真实签名/参数/返回 + 实现状态。Base path：`/api/method/erpnext_ai.api.*`

## 一、会话（conversation）

### `conversation.create`
- 参数：`agent_profile`（默认 "default"）、`title`
- 返回：`{ conversation_id, title }`
- 状态：✅ 已实现

### `conversation.list`
- 参数：无
- 返回：`{ conversations: [{ conversation_id, title, updated_at }] }`
- 状态：✅ 已实现

### `conversation.history`
- 参数：`conversation_id`
- 返回：`{ messages: [{ id, role, content, tool_calls, created_at }] }`
- 状态：✅ 已实现

## 二、智能体执行（agent）

### `agent.run`
- 参数：`conversation_id`、`message`
- 返回：`{ message_id, reply, tasks, tool_calls }`
- 状态：✅ 已实现（非流式闭环）

### `agent.run_stream`
- 参数：`conversation_id`、`message`
- 返回：SSE 流（事件见 02 契约 §三）
- 状态：✅ 后端已实现并经真机验证（火山方舟 Coding Plan，事件流 plan/tool_call/tool_result/token/done 完整、中文正常），前端未接入

### `agent.approve`
- 参数：`task_id`、`approved`
- 返回：`{ task_id, approved, executed }`
- 状态：✅ 已实现（高危工具重放）

## 三、任务树（task）

### `task.tree`
- 参数：`conversation_id`
- 返回：`{ tasks: [递归树] }`
- 状态：✅ 已实现

### `task.get`
- 参数：`task_id`
- 返回：`{ task_id, title, status, plan_json, result, tool_calls }`
- 状态：✅ 已实现

## 四、运行日志（log）

### `log.list`
- 参数：`conversation_id`、`task_id`、`limit`
- 返回：`{ logs: [{ id, step, event, payload, latency_ms, created_at }] }`
- 状态：✅ 已实现

## 五、配置与工具（config）

### `config.get`
- 参数：`agent_profile`
- 返回：`{ agent_profile, model, memory_enabled, tool_whitelist }`（不含密钥）
- 状态：✅ 已实现

### `config.tools`
- 参数：无
- 返回：`{ tools: [{ name, label, description, risk_level }] }`（28 个）
- 状态：✅ 已实现

## 六、记忆（memory）

### `memory.list`
- 参数：`conversation_id`、`limit`
- 返回：`{ memories: [{ id, kind, content, importance }] }`
- 状态：✅ 已实现

### `memory.delete`
- 参数：`memory_id`
- 返回：`{ deleted }`
- 状态：✅ 已实现

## 七、数字人（digital_human）

### `digital_human.config`
- 参数：无
- 返回：`{ model_url, tts_enabled, voice }`（占位）
- 状态：⚠️ 占位，`model3.json` 待补

## 八、工具清单（28 个）

| 工具 | 说明 | 风险 |
|---|---|---|
| `doc_crud.get` | 读取单据（可选 fields） | low |
| `doc_crud.list` | 查询单据列表（支持分页 start） | low |
| `doc_crud.create` | 新建单据 | high |
| `doc_crud.update` | 更新单据 | high |
| `doc_crud.delete` | 删除单据 | high |
| `doc_crud.submit` | 提交单据 | high |
| `doc_crud.cancel` | 取消单据 | high |
| `report.run` | 运行报表（行数截断） | low |
| `report.count` | 统计数量 | low |
| `report.sql` | 只读 SQL（参数化） | high |
| `workflow.apply` | 工作流动作 | high |
| `workflow.set_state` | 设置工作流状态 | high |
| `search.global` | 全局搜索（跨 DocType） | low |
| `search.doc` | 字段模糊搜索 | low |
| `system.whoami` | 当前用户与角色 | low |
| `system.list_doctypes` | 列出 DocType | low |
| `system.get_doctype_schema` | DocType 字段结构 | low |
| `system.list_modules` | 模块清单 | low |
| `system.site_info` | 站点信息 | low |
| `production_plan.list` | 生产计划列表 | low |
| `production_plan.get` | 生产计划详情 | low |
| `production_plan.list_work_orders` | 工单列表 | low |
| `production_plan.get_work_order` | 工单详情 | low |
| `production_plan.workstation_capacity` | 工作中心产能 | low |
| `production_plan.make_work_order` | 生成工单 | high |
| `production_plan.schedule` | 工序排程（倒排/正排 + 产能约束） | high |
| `integration.list_endpoints` | 外部端点列表 | low |
| `integration.http_call` | 调用外部系统（HMAC 签名） | high |
