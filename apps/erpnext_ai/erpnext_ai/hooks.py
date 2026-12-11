# -*- coding: utf-8 -*-
"""erpnext-ai hooks：注册 DocType、权限、API、前端资源等。"""

app_name = "erpnext_ai"
app_title = "ERPNext AI 智能体"
app_publisher = "erpnext-ai"
app_description = "在 ERPNext 中嵌入 AI 智能体，实现 ERP 自动化管理"
app_icon = "octicon octicon-sparkle-fill"
app_color = "blue"
app_email = "ai@example.com"
app_license = "MIT"

# ---------------------------------------------------------------------------
# 模块路由：apps/erpnext_ai/erpnext_ai/doctype 下的所有 DocType
# ---------------------------------------------------------------------------
# 由 bench 扫描 doctype 目录自动注册，无需逐个列出。

# ---------------------------------------------------------------------------
# 权限：哪些角色可访问本 App 的 DocType
# ---------------------------------------------------------------------------
has_permission = {
    "AI Agent Profile": "erpnext_ai.ai.doctype.ai_agent_profile.ai_agent_profile.has_permission",
}

# ---------------------------------------------------------------------------
# 对外白名单方法：供前端 frappe.call / REST 调用
# ---------------------------------------------------------------------------
override_whitelisted_methods = {}

# ---------------------------------------------------------------------------
# 前端资源（Vue 面板构建产物）
# 由 frontend/ 下 `pnpm build` 产出到 erpnext_ai/public/erpnext_ai/ 后，
# 通过 app_include_js/css 挂载到 Desk。dev 模式走 Vite proxy，不依赖此产物。
# ---------------------------------------------------------------------------
app_include_js = [
    "/assets/erpnext_ai/erpnext_ai/js/index.js",
]
app_include_css = [
    "/assets/erpnext_ai/erpnext_ai/assets/index.css",
]

# ---------------------------------------------------------------------------
# 站点级事件钩子（可选）
# ---------------------------------------------------------------------------
doc_events = {}

# ---------------------------------------------------------------------------
# 计划任务 / 后台任务
# ---------------------------------------------------------------------------
scheduler_events = {}

# ---------------------------------------------------------------------------
# 权限角色映射（可选）
# ---------------------------------------------------------------------------
permission_query_conditions = {}
has_web_view = {}
website_route_rules = []
