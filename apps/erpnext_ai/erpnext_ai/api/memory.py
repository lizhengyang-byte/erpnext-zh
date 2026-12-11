# -*- coding: utf-8 -*-
"""记忆 API（memory）。

对应契约 §6：list / delete。
"""

import frappe

from erpnext_ai.core import memory as memory_service
from erpnext_ai.api._security import get_owned_conversation


def _envelope(data=None, error=None):
    if error:
        return {"ok": False, "data": None, "error": error}
    return {"ok": True, "data": data, "error": None}


@frappe.whitelist()
def list(conversation_id=None, limit=20):
    """查询记忆（会话须属于当前用户）。"""
    if conversation_id:
        conv = get_owned_conversation(conversation_id)
        if conv is None:
            return _envelope(error={"code": "CONV_NOT_FOUND", "message": "会话不存在"})
    mems = memory_service.list_memory(conversation_id=conversation_id, limit=int(limit))
    return _envelope(
        {
            "memories": [
                {
                    "id": m["name"],
                    "kind": m["kind"],
                    "content": m["content"],
                    "importance": m["importance"],
                }
                for m in mems
            ]
        }
    )


@frappe.whitelist()
def delete(memory_id=None):
    """删除记忆（仅限记忆所属用户或 System Manager）。"""
    if not memory_id or not frappe.db.exists("AI Memory", memory_id):
        return _envelope(error={"code": "MEM_NOT_FOUND", "message": "记忆不存在"})

    mem = frappe.get_doc("AI Memory", memory_id)
    is_owner = mem.user == frappe.session.user
    is_admin = "System Manager" in frappe.get_roles(frappe.session.user)
    if not is_owner and not is_admin:
        frappe.throw("无权删除该记忆", frappe.PermissionError)

    memory_service.delete_memory(memory_id)
    return _envelope({"deleted": memory_id})
