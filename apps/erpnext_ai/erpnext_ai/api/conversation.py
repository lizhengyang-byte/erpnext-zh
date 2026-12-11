# -*- coding: utf-8 -*-
"""会话 API（conversation）。

对应契约 §1：create / list / history。
"""

import frappe

from erpnext_ai.api._security import get_owned_conversation


def _envelope(data=None, error=None):
    """统一响应信封。"""
    if error:
        return {"ok": False, "data": None, "error": error}
    return {"ok": True, "data": data, "error": None}


@frappe.whitelist()
def create(agent_profile="default", title=None):
    """创建会话。"""
    if not frappe.db.exists("AI Agent Profile", agent_profile):
        return _envelope(
            error={"code": "PROFILE_INVALID", "message": f"配置不存在: {agent_profile}"}
        )
    title = title or "新会话"
    doc = frappe.get_doc(
        {
            "doctype": "AI Conversation",
            "agent_profile": agent_profile,
            "user": frappe.session.user,
            "title": title,
            "status": "active",
        }
    )
    doc.insert(ignore_permissions=True)
    return _envelope({"conversation_id": doc.name, "title": doc.title})


@frappe.whitelist()
def list():
    """列出当前用户的会话。"""
    convs = frappe.get_all(
        "AI Conversation",
        filters={"user": frappe.session.user, "status": "active"},
        fields=["name", "title", "updated_at"],
        order_by="modified desc",
        limit_page_length=50,
    )
    return _envelope(
        {
            "conversations": [
                {
                    "conversation_id": c["name"],
                    "title": c["title"],
                    "updated_at": c["updated_at"],
                }
                for c in convs
            ]
        }
    )


@frappe.whitelist()
def history(conversation_id=None):
    """获取会话历史消息（仅限会话拥有者或 System Manager）。"""
    conv = get_owned_conversation(conversation_id)
    if conv is None:
        return _envelope(error={"code": "CONV_NOT_FOUND", "message": "会话不存在"})
    msgs = frappe.get_all(
        "AI Message",
        filters={"conversation": conversation_id},
        fields=["name", "role", "content", "tool_calls", "created_at"],
        order_by="creation asc",
    )
    return _envelope(
        {
            "messages": [
                {
                    "id": m["name"],
                    "role": m["role"],
                    "content": m["content"],
                    "tool_calls": m["tool_calls"] or [],
                    "created_at": m["created_at"],
                }
                for m in msgs
            ]
        }
    )
