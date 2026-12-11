# -*- coding: utf-8 -*-
"""任务树 API（task）。

对应契约 §3：tree / get。
"""

import frappe

from erpnext_ai.core import planner as planner_service
from erpnext_ai.api._security import get_owned_conversation, get_owned_task


def _envelope(data=None, error=None):
    if error:
        return {"ok": False, "data": None, "error": error}
    return {"ok": True, "data": data, "error": None}


@frappe.whitelist()
def tree(conversation_id=None):
    """获取任务树（仅限会话拥有者或 System Manager）。"""
    conv = get_owned_conversation(conversation_id)
    if conv is None:
        return _envelope(error={"code": "CONV_NOT_FOUND", "message": "会话不存在"})
    return _envelope({"tasks": planner_service.get_task_tree(conversation_id)})


@frappe.whitelist()
def get(task_id=None):
    """获取任务详情（仅限任务所属会话拥有者或 System Manager）。"""
    t = get_owned_task(task_id)
    if t is None:
        return _envelope(error={"code": "TASK_NOT_FOUND", "message": "任务不存在"})
    tool_calls = frappe.get_all(
        "AI Run Log",
        filters={"task": task_id, "event": ["in", ["tool_call", "tool_result"]]},
        fields=["event", "payload"],
        order_by="creation asc",
    )
    return _envelope(
        {
            "task_id": t.name,
            "title": t.title,
            "status": t.status,
            "plan_json": t.plan_json,
            "result": t.result,
            "tool_calls": [{"event": c["event"], "payload": c["payload"]} for c in tool_calls],
        }
    )
