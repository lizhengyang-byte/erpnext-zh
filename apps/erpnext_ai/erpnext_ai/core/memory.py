# -*- coding: utf-8 -*-
"""记忆管理（长期记忆）。

- 从会话抽取可复用事实/偏好，写入 ai_memory；
- 检索时按 agent_profile / user 作用域 + 关键字过滤；
- 本阶段不依赖向量库：embedding 字段预留，检索用文本匹配 + importance 排序。
"""

import frappe


def save_memory(agent_profile, content, kind="fact", user=None, importance=0.5):
    """写入一条记忆。"""
    doc = frappe.get_doc(
        {
            "doctype": "AI Memory",
            "agent_profile": agent_profile,
            "user": user,
            "kind": kind,
            "content": content,
            "importance": importance,
        }
    )
    doc.insert(ignore_permissions=True)
    return doc.name


def retrieve_memory(agent_profile, user=None, query=None, limit=5):
    """检索记忆：按作用域过滤，query 命中 content 的优先。"""
    filters = {"agent_profile": agent_profile}
    if user:
        filters["user"] = user
    memories = frappe.get_all(
        "AI Memory",
        filters=filters,
        fields=["name", "kind", "content", "importance", "created_at"],
        order_by="importance desc, creation desc",
        limit_page_length=limit * 3,
    )
    if query:
        q = query.lower()
        scored = []
        for m in memories:
            score = 0
            if q in (m["content"] or "").lower():
                score += 1
            scored.append((score, m))
        scored.sort(key=lambda x: (-x[0], -x[1]["importance"]))
        memories = [m for _, m in scored]
    return memories[:limit]


def list_memory(conversation_id=None, limit=20):
    """按会话（可选）列出记忆，供调试/面板展示。"""
    filters = {}
    if conversation_id:
        # 通过会话定位 agent_profile 与 user
        conv = frappe.get_doc("AI Conversation", conversation_id)
        filters["agent_profile"] = conv.agent_profile
        filters["user"] = conv.user
    return frappe.get_all(
        "AI Memory",
        filters=filters,
        fields=["name", "kind", "content", "importance", "created_at"],
        order_by="creation desc",
        limit_page_length=limit,
    )


def delete_memory(memory_id):
    """删除一条记忆。"""
    frappe.delete_doc("AI Memory", memory_id, ignore_permissions=True)
    return True
