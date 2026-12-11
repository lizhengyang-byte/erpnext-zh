# -*- coding: utf-8 -*-
"""运行日志 API（log）。

对应契约 §4：list。
"""

import frappe

from erpnext_ai.api._security import get_owned_conversation


def _envelope(data=None, error=None):
    if error:
        return {"ok": False, "data": None, "error": error}
    return {"ok": True, "data": data, "error": None}


@frappe.whitelist()
def list(conversation_id=None, task_id=None, limit=50):
    """查询运行日志（会话须属于当前用户）。"""
    if conversation_id:
        conv = get_owned_conversation(conversation_id)
        if conv is None:
            return _envelope(error={"code": "CONV_NOT_FOUND", "message": "会话不存在"})
    filters = {}
    if conversation_id:
        filters["conversation"] = conversation_id
    if task_id:
        filters["task"] = task_id
    logs = frappe.get_all(
        "AI Run Log",
        filters=filters,
        fields=["name", "step", "event", "payload", "latency_ms", "created_at"],
        order_by="creation asc",
        limit_page_length=int(limit),
    )
    return _envelope(
        {
            "logs": [
                {
                    "id": l["name"],
                    "step": l["step"],
                    "event": l["event"],
                    "payload": l["payload"],
                    "latency_ms": l["latency_ms"],
                    "created_at": l["created_at"],
                }
                for l in logs
            ]
        }
    )
