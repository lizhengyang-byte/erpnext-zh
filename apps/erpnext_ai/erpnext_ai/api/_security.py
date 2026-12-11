# -*- coding: utf-8 -*-
"""API 层安全辅助：会话/任务归属校验，防止越权访问。

所有按 conversation_id / task_id 查询的接口，都必须先校验
「当前登录用户是否拥有该资源」，否则任何登录用户都能通过
别人的 conversation_id 读取消息、日志，甚至以该会话身份触发工具。
"""

import frappe


def get_owned_conversation(conversation_id):
    """校验会话存在且属于当前用户，返回会话文档；否则返回 None。

    规则：
    - 会话不存在 -> None（上层返回 CONV_NOT_FOUND）；
    - 会话存在但不属于当前用户，且当前用户不是 System Manager -> 抛 PermissionError；
    - System Manager 可访问所有会话（运维/审计需要）。
    """
    if not conversation_id or not frappe.db.exists("AI Conversation", conversation_id):
        return None

    conv = frappe.get_doc("AI Conversation", conversation_id)

    is_owner = conv.user == frappe.session.user
    is_admin = "System Manager" in frappe.get_roles(frappe.session.user)
    if not is_owner and not is_admin:
        frappe.throw(
            "无权访问该会话",
            frappe.PermissionError,
        )

    return conv


def assert_owned_conversation(conversation_id):
    """校验会话归属，返回会话文档；无权限/不存在时抛异常。"""
    conv = get_owned_conversation(conversation_id)
    if conv is None:
        frappe.throw("会话不存在", frappe.DoesNotExistError)
    return conv


def get_owned_task(task_id):
    """校验任务存在且属于当前用户可访问的会话，返回任务文档；否则 None。"""
    if not task_id or not frappe.db.exists("AI Task", task_id):
        return None

    task = frappe.get_doc("AI Task", task_id)
    # 任务关联会话的归属校验（会抛 PermissionError 若无权限）
    assert_owned_conversation(task.conversation)
    return task
