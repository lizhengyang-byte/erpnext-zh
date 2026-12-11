# -*- coding: utf-8 -*-
"""Agent 执行 API（agent）。

对应契约 §2：run（非流式）/ run_stream（SSE）/ approve。
"""

import json

import frappe

from erpnext_ai.core.agent_loop import AgentRunner
from erpnext_ai.api._security import get_owned_conversation, get_owned_task


def _envelope(data=None, error=None):
    if error:
        return {"ok": False, "data": None, "error": error}
    return {"ok": True, "data": data, "error": None}


@frappe.whitelist()
def run(conversation_id=None, message=None):
    """非流式执行一轮对话。"""
    conv = get_owned_conversation(conversation_id)
    if conv is None:
        return _envelope(error={"code": "CONV_NOT_FOUND", "message": "会话不存在"})
    if not message:
        return _envelope(error={"code": "INVALID", "message": "message 不能为空"})

    runner = AgentRunner(conversation_id)
    result = runner.run(message)

    if result.get("error"):
        return _envelope(error=result["error"])

    # 取最后一条 assistant 消息 id 作为 message_id
    last = frappe.db.get_value(
        "AI Message",
        {"conversation": conversation_id, "role": "assistant"},
        "name",
        order_by="creation desc",
    )
    return _envelope(
        {
            "message_id": last,
            "reply": result["reply"],
            "tasks": result["tasks"],
            "tool_calls": result["tool_calls"],
        }
    )


@frappe.whitelist()
def approve(task_id=None, approved=True):
    """审批动作（供高危工具二次确认）。

    安全约束：
    - 仅任务所属会话的拥有者（或 System Manager）可审批；
    - 审批通过后，真正执行该任务待执行的高危工具。
    """
    task = get_owned_task(task_id)
    if task is None:
        return _envelope(error={"code": "TASK_NOT_FOUND", "message": "任务不存在"})

    # 记录审批结果到日志
    frappe.get_doc(
        {
            "doctype": "AI Run Log",
            "conversation": task.conversation,
            "task": task_id,
            "event": "approval",
            "payload": {"approved": bool(approved)},
        }
    ).insert(ignore_permissions=True)

    # 审批通过：真正执行挂起的高危工具（若任务记录了待执行工具与参数）
    executed = None
    if approved and task.get("pending_tool"):
        from erpnext_ai.core import tool_registry

        pending = task.pending_tool
        # pending_tool 是 JSON 字段，读回是字符串，需先反序列化成 dict
        # （否则 pending.get("tool") 抛「'str' object has no attribute 'get'」）。
        if isinstance(pending, str):
            try:
                pending = json.loads(pending)
            except (TypeError, ValueError):
                pending = {}
        try:
            result = tool_registry.execute_tool(
                pending.get("tool"),
                pending.get("args") or {},
                whitelist=None,
                auto_approve=True,
            )
            executed = {"ok": True, "result": result}
            task.mark_done(result=json.dumps(result, ensure_ascii=False, default=str))
        except Exception as e:  # noqa: BLE001
            executed = {"ok": False, "error": str(e)}
            task.mark_failed(result=str(e))

    return _envelope({"task_id": task_id, "approved": bool(approved), "executed": executed})


@frappe.whitelist(allow_guest=False)
def run_stream(conversation_id=None, message=None):
    """SSE 流式执行（契约 §2.2）。

    事件：plan / tool_call / tool_result / token / approval_required / done / error。
    返回 SSE 生成器，由 Frappe 流式输出。
    """
    conv = get_owned_conversation(conversation_id)
    if conv is None:
        return _envelope(error={"code": "CONV_NOT_FOUND", "message": "会话不存在"})
    if not message:
        return _envelope(error={"code": "INVALID", "message": "message 不能为空"})

    runner = AgentRunner(conversation_id)

    def sse_frames():
        """把 run_stream 的事件 yield 转成 SSE 文本帧。"""
        try:
            for event, data in runner.run_stream(message):
                yield f"event: {event}\n"
                yield f"data: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"
        except Exception as e:  # noqa: BLE001
            yield "event: error\n"
            yield f"data: {json.dumps({'code': 'INTERNAL', 'message': str(e)}, ensure_ascii=False)}\n\n"

    frappe.local.response["type"] = "sse"
    frappe.local.response["http_status_code"] = 200
    frappe.local.response["headers"] = {
        "Cache-Control": "no-cache",
        "X-Accel-Buffering": "no",
    }
    return sse_frames()
