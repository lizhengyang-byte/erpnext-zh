# 04 · 安装部署

## 一、前置要求

| 项 | 要求 |
|---|---|
| ERPNext | 17.0.0-dev（Frappe ≥ 17.0.0-dev） |
| Python | ≥ 3.10 |
| 数据库 | MariaDB（随 bench 安装） |
| 前端 | Node.js + pnpm（构建 Vue 面板） |
| 大模型 | 任意 OpenAI 兼容服务（OpenAI/DeepSeek/Moonshot/通义/Ollama） |

## 二、安装（3 步）

在 bench 目录执行：

```bash
# 1. 获取 app
bench get-app erpnext_ai <repo-url>

# 2. 安装到站点
bench --site <site> install-app erpnext_ai

# 3. 迁移
bench --site <site> migrate
```

## 三、前端构建

```bash
cd apps/erpnext_ai/erpnext_ai/frontend
pnpm install
pnpm build        # 产物输出到 ../public/，由 hooks.py 挂载
bench build       # 在 bench 目录收集静态资源
```

开发模式：`pnpm dev` 走 Vite proxy（`/api` 代理到 `localhost:8000`），不依赖构建产物。

## 四、模型配置

1. 安装后在「AI Agent Profile」新建配置；
2. 填写 `base_url`（如 `https://api.deepseek.com/v1`）、`api_key`、`model`（如 `deepseek-chat`）；
3. 按需设置系统提示词、采样温度、最大输出 token、长期记忆开关；
4. 在「AI Tool Registry」配置工具白名单与审批策略。

## 五、排产与对接配置（可选）

- **生产排产**：需制造模块已建数据（工单 Work Order、工作中心 Workstation、工序 Operation）。工具 `production_plan.*` 直接读取这些数据。
- **外部对接**：在「AI Integration Endpoint」新建端点，填 Base URL 与可选签名密钥，`integration.http_call` 只允许调用已配置端点。

## 六、FAQ

**Q：工具需要审批，怎么通过？**
A：高危工具执行时任务置 `pending_approval`，调用 `agent.approve`（task_id + approved=true）重放执行。

**Q：为什么对话没有工具调用？**
A：检查「AI Agent Profile」的工具白名单是否为空（空=全部）或未包含目标工具；检查「AI Tool Registry」是否禁用了该工具。

**Q：模型调用报错？**
A：确认 `base_url` 不含尾部 `/chat/completions` 的重复拼接（客户端会自动补 `/v1`）；确认 `api_key` 有效。

## 七、已知限制

- 排产算法为「交期倒排/正排 + 产能约束」启发式，产能冲突只报告不自动重排（真正 APS 后续阶段）。
- 数字人 `digital_human.config` 为占位，`models/default.model3.json` 待补。
- 记忆检索为文本匹配 + importance 排序，`embedding` 字段预留向量化。
