# -*- coding: utf-8 -*-
"""配置与工具 API（config）。

对应契约 §5：get / tools。
"""

import frappe

from erpnext_ai.core import tool_registry


def _envelope(data=None, error=None):
    if error:
        return {"ok": False, "data": None, "error": error}
    return {"ok": True, "data": data, "error": None}


@frappe.whitelist()
def get(agent_profile="default"):
    """获取智能体配置（不含密钥）。"""
    if not frappe.db.exists("AI Agent Profile", agent_profile):
        return _envelope(error={"code": "PROFILE_INVALID", "message": "配置不存在"})
    doc = frappe.get_doc("AI Agent Profile", agent_profile)
    whitelist = [r.tool_name for r in doc.tool_whitelist if r.tool_name]
    return _envelope(
        {
            "agent_profile": doc.name,
            "model": doc.model,
            "memory_enabled": doc.memory_enabled,
            "tool_whitelist": whitelist,
        }
    )


@frappe.whitelist()
def tools():
    """获取可用工具清单。"""
    result = [
        {
            "name": t["name"],
            "label": t.get("label"),
            "description": t.get("description"),
            "risk_level": t.get("risk_level", "low"),
        }
        for t in tool_registry.all_tools()
    ]
    return _envelope({"tools": result})


@frappe.whitelist()
def csrf():
    """返回当前会话的 CSRF token。

    独立部署的前端（如静态页面 / iframe 内嵌）走 fetch 调用白名单方法时，
    需要携带 X-Frappe-CSRF-Token 头。此 GET 接口无需 CSRF 即可获取。
    """
    from frappe.sessions import get_csrf_token

    return _envelope({"csrf_token": get_csrf_token()})
