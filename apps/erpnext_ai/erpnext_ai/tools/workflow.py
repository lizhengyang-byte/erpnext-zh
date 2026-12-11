# -*- coding: utf-8 -*-
"""工作流动作工具（workflow）。

触发工作流/审批动作，风险 high。
"""

import frappe

from erpnext_ai.tools.doc_crud import _guard_doctype


def apply_workflow(doctype, name, action):
    """对单据应用一个工作流动作。"""
    _guard_doctype(doctype, write=True)
    doc = frappe.get_doc(doctype, name)
    doc.apply_workflow(action) if hasattr(doc, "apply_workflow") else frappe.throw(
        "该 DocType 不支持工作流动作"
    )
    return {"name": doc.name, "workflow_state": doc.get("workflow_state")}


def set_state(doctype, name, state):
    """直接设置工作流状态。"""
    _guard_doctype(doctype, write=True)
    doc = frappe.get_doc(doctype, name)
    doc.set("workflow_state", state)
    doc.save(ignore_permissions=False)
    return {"name": doc.name, "workflow_state": state}


TOOLS = [
    {
        "name": "workflow.apply",
        "label": "工作流动作",
        "description": "对单据应用一个工作流动作（如 Approve/Reject）",
        "risk_level": "high",
        "schema": {
            "type": "object",
            "properties": {
                "doctype": {"type": "string"},
                "name": {"type": "string"},
                "action": {"type": "string"},
            },
            "required": ["doctype", "name", "action"],
        },
        "execute": apply_workflow,
    },
    {
        "name": "workflow.set_state",
        "label": "设置工作流状态",
        "description": "直接设置单据的 workflow_state",
        "risk_level": "high",
        "schema": {
            "type": "object",
            "properties": {
                "doctype": {"type": "string"},
                "name": {"type": "string"},
                "state": {"type": "string"},
            },
            "required": ["doctype", "name", "state"],
        },
        "execute": set_state,
    },
]
