# -*- coding: utf-8 -*-
"""会话 API（conversation）。

对应契约 §1：create / list / history，另提供归档、重命名、删除等会话管理能力。
"""

import json

import frappe

from erpnext_ai.api._security import get_owned_conversation


def _parse_tool_calls(raw):
    """把 AI Message.tool_calls（JSON 字符串，OpenAI 格式）规整成前端需要的
    [{tool, args}] 列表，避免前端把字符串当数组逐字符遍历（渲染出一堆 🔧 空芯片）。
    """
    if not raw:
        return []
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except (ValueError, TypeError):
            return []
    out = []
    for tc in raw or []:
        if not isinstance(tc, dict):
            continue
        fn = tc.get("function") or {}
        out.append(
            {
                "tool": fn.get("name") or tc.get("tool") or "?",
                "args": fn.get("arguments") or tc.get("args") or "",
            }
        )
    return out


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
def list(status="active"):
    """列出当前用户的会话。

    status: active（默认，活跃）/ archived（已归档）/ all（全部）。
    """
    filters = {"user": frappe.session.user}
    if status and status != "all":
        filters["status"] = status
    convs = frappe.get_all(
        "AI Conversation",
        filters=filters,
        fields=["name", "title", "status", "updated_at"],
        order_by="modified desc",
        limit=100,
    )
    return _envelope(
        {
            "conversations": [
                {
                    "conversation_id": c["name"],
                    "title": c["title"],
                    "status": c["status"],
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
                    "tool_calls": _parse_tool_calls(m["tool_calls"]),
                    "created_at": m["created_at"],
                }
                for m in msgs
            ]
        }
    )


def _get_owned(conversation_id):
    """返回当前用户拥有的会话文档；无权或不存在时返回 None。"""
    return get_owned_conversation(conversation_id)


@frappe.whitelist()
def archive(conversation_id=None):
    """归档会话（status -> archived）。"""
    conv = _get_owned(conversation_id)
    if conv is None:
        return _envelope(error={"code": "CONV_NOT_FOUND", "message": "会话不存在"})
    frappe.db.set_value("AI Conversation", conversation_id, "status", "archived")
    return _envelope({"conversation_id": conversation_id, "status": "archived"})


@frappe.whitelist()
def unarchive(conversation_id=None):
    """取消归档（status -> active）。"""
    conv = _get_owned(conversation_id)
    if conv is None:
        return _envelope(error={"code": "CONV_NOT_FOUND", "message": "会话不存在"})
    frappe.db.set_value("AI Conversation", conversation_id, "status", "active")
    return _envelope({"conversation_id": conversation_id, "status": "active"})


@frappe.whitelist()
def rename(conversation_id=None, title=None):
    """重命名会话标题。"""
    conv = _get_owned(conversation_id)
    if conv is None:
        return _envelope(error={"code": "CONV_NOT_FOUND", "message": "会话不存在"})
    if not title:
        return _envelope(error={"code": "INVALID", "message": "title 不能为空"})
    frappe.db.set_value("AI Conversation", conversation_id, "title", title)
    return _envelope({"conversation_id": conversation_id, "title": title})


@frappe.whitelist()
def delete(conversation_id=None):
    """删除会话（及其消息，仅限拥有者或 System Manager）。"""
    conv = _get_owned(conversation_id)
    if conv is None:
        return _envelope(error={"code": "CONV_NOT_FOUND", "message": "会话不存在"})
    # 删除关联消息
    frappe.db.delete("AI Message", {"conversation": conversation_id})
    frappe.delete_doc("AI Conversation", conversation_id, ignore_permissions=True)
    return _envelope({"deleted": conversation_id})
