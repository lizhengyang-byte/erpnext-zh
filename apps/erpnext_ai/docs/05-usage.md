# 05 · 使用说明

## 一、业务用户指南

### 用自然语言操作 ERP

在「AI 智能体」面板发起对话，智能体会自动规划并调用工具。典型场景：

- **查询**：「列出今天到期的销售订单」「销售订单有哪些字段」
- **建单**：「帮我建一张客户为 A 的销售订单」（高危，需审批后执行）
- **报表**：「跑一下月度利润表」
- **排产**：「把这三个工单按交期倒排一下」（工序级排程，写回计划时间）
- **对接**：「把排产结果推到 MES」（需管理员先配置端点）

### 高危操作审批

删除、提交、取消、工作流、SQL、排产、对接等操作会暂停，需人工在任务上确认后才真正执行。

## 二、管理员指南

### 1. 配置智能体（AI Agent Profile）

- 大模型参数：`base_url` / `api_key` / `model`（API Key 加密存储）。
- 系统提示词：定义智能体角色与边界。
- 工具白名单：子表「AI Tool Whitelist Item」勾选允许的工具，空 = 全部。

### 2. 配置工具审批策略（AI Tool Registry）

- 每个工具可设 `enabled`（启用）、`requires_approval`（强制审批）、`risk_level`。
- 未在注册表的工具按内置 `risk_level` 判定：high 自动要求审批。

### 3. 配置外部端点（AI Integration Endpoint）

- 新建端点：Base URL + 可选签名密钥（HMAC-SHA256）。
- 智能体只能调用已启用端点，不能任意指定 URL（SSRF 防护）。

### 4. 审计

- 「AI Run Log」记录每次 LLM 调用与工具执行的 event / payload / latency_ms，可回溯。
- 「AI Memory」可查看、删除长期记忆。

## 三、权限模型

| 对象 | 权限 |
|---|---|
| AI Agent Profile | 仅 System Manager 管理 |
| AI Conversation / Task / Memory | 会话拥有者或 System Manager |
| 工具执行 | 以当前登录用户身份，受 Frappe 权限约束 |

## 四、API 调用示例

```bash
# 创建会话
curl -X POST http://<site>/api/method/erpnext_ai.api.conversation.create \
  -H "Authorization: token <api_key>:<api_secret>" \
  -H "Content-Type: application/json" \
  -d '{"agent_profile": "default", "title": "测试"}'

# 发送消息（非流式）
curl -X POST http://<site>/api/method/erpnext_ai.api.agent.run \
  -H "Authorization: token <api_key>:<api_secret>" \
  -H "Content-Type: application/json" \
  -d '{"conversation_id": "CONV-00001", "message": "列出今天到期的销售订单"}'
```
