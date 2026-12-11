# -*- coding: utf-8 -*-
"""任务规划树（Planner）。

把用户指令拆成子任务，落库 ai_task（parent_task 构成树）。
本阶段用轻量方案：由 LLM 产出 plan（任务列表）落库；执行顺序按声明顺序。
"""

import frappe


def create_task(conversation, title, parent_task=None, plan_json=None, status="pending"):
    """创建一条 ai_task 并返回文档。"""
    task = frappe.get_doc(
        {
            "doctype": "AI Task",
            "conversation": conversation,
            "parent_task": parent_task,
            "title": title,
            "status": status,
            "plan_json": plan_json,
        }
    )
    task.insert(ignore_permissions=True)
    return task


def build_plan(conversation, tasks_spec):
    """根据 tasks_spec（list of {title, children?}）落库任务树。

    返回顶层任务列表（name, title）。
    """
    roots = []

    def _recurse(spec, parent=None):
        task = create_task(
            conversation,
            spec.get("title", "未命名任务"),
            parent_task=parent,
            plan_json=spec.get("plan_json"),
        )
        if parent is None:
            roots.append(task)
        for child in spec.get("children") or []:
            _recurse(child, parent=task.name)
        return task

    for spec in tasks_spec or []:
        _recurse(spec)
    return roots


def get_task_tree(conversation_id):
    """读取某会话的任务树（嵌套 children）。"""
    tasks = frappe.get_all(
        "AI Task",
        filters={"conversation": conversation_id},
        fields=["name", "parent_task", "title", "status", "result"],
        order_by="creation asc",
    )
    by_parent = {}
    roots = []
    for t in tasks:
        t["children"] = []
        by_parent[t["name"]] = t
    for t in tasks:
        if t["parent_task"] and t["parent_task"] in by_parent:
            by_parent[t["parent_task"]]["children"].append(t)
        else:
            roots.append(t)

    def _to_dict(t):
        return {
            "task_id": t["name"],
            "parent_task": t["parent_task"],
            "title": t["title"],
            "status": t["status"],
            "result": t["result"],
            "children": [_to_dict(c) for c in t["children"]],
        }

    return [_to_dict(r) for r in roots]
