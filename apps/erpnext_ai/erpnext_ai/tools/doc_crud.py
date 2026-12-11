# -*- coding: utf-8 -*-
"""单据增删改查工具（doc_crud）。

以当前登录用户身份、受 Frappe 权限约束，封装 DocType 的
get / list / create / update / delete / submit / cancel。
风险：high（写操作）。

安全约束：禁止对系统敏感 DocType 执行写操作，防止 LLM 被注入后
篡改用户、角色、密钥等。
"""

import frappe

# 禁止任何写操作触碰的系统敏感 DocType（读操作允许）
_FORBIDDEN_WRITE_DOCTYPES = {
    "User",
    "Role",
    "User Permission",
    "OAuth Client",
    "OAuth Bearer Token",
    "API Secret",
    "System Settings",
    "Installed Application",
    "DocType",
    "Custom Field",
    "Module Def",
    "Server Script",
    "Client Script",
    "Webhook",
    "Scheduled Job Type",
}


def _guard_doctype(doctype, write=False):
    """校验 doctype 是否允许操作；写操作额外做黑名单拦截。"""
    if not doctype or not isinstance(doctype, str):
        frappe.throw("doctype 不能为空")
    if write and doctype in _FORBIDDEN_WRITE_DOCTYPES:
        frappe.throw(f"禁止对该 DocType 执行写操作: {doctype}", frappe.PermissionError)
    return doctype


def _doc_to_dict(doc):
    """把 Document 转成可 JSON 化的 dict。"""
    if hasattr(doc, "as_dict"):
        return doc.as_dict()
    return dict(doc)


def get(doctype, name, fields=None):
    """读取单个单据。fields 可选：只返回指定字段（含子表字段名）。"""
    _guard_doctype(doctype)
    doc = frappe.get_doc(doctype, name)
    data = _doc_to_dict(doc)
    if fields:
        data = {k: v for k, v in data.items() if k in fields}
    return data


def list(doctype, filters=None, fields=None, limit=20, order_by="modified desc", start=0):
    """查询单据列表。start 为分页偏移。"""
    _guard_doctype(doctype)
    filters = filters or {}
    fields = fields or ["name"]
    limit = min(int(limit), 500)
    start = max(int(start or 0), 0)
    return frappe.get_all(
        doctype,
        filters=filters,
        fields=fields,
        limit_page_length=limit,
        start=start,
        order_by=order_by,
    )


def create(doctype, values):
    """新建单据（受当前用户权限约束）。"""
    _guard_doctype(doctype, write=True)
    values = values or {}
    doc = frappe.get_doc({"doctype": doctype, **values})
    doc.insert(ignore_permissions=False)
    return {"name": doc.name}


def update(doctype, name, values):
    """更新单据（受当前用户权限约束）。"""
    _guard_doctype(doctype, write=True)
    values = values or {}
    doc = frappe.get_doc(doctype, name)
    for k, v in values.items():
        doc.set(k, v)
    doc.save(ignore_permissions=False)
    return {"name": doc.name}


def delete(doctype, name):
    """删除单据（受当前用户权限约束）。"""
    _guard_doctype(doctype, write=True)
    frappe.delete_doc(doctype, name, ignore_permissions=False)
    return {"deleted": name}


def submit(doctype, name):
    """提交单据（受当前用户权限约束）。"""
    _guard_doctype(doctype, write=True)
    doc = frappe.get_doc(doctype, name)
    doc.submit()
    return {"name": doc.name, "docstatus": doc.docstatus}


def cancel(doctype, name):
    """取消单据（受当前用户权限约束）。"""
    _guard_doctype(doctype, write=True)
    doc = frappe.get_doc(doctype, name)
    doc.cancel()
    return {"name": doc.name, "docstatus": doc.docstatus}


TOOLS = [
    {
        "name": "doc_crud.get",
        "label": "读取单据",
        "description": "读取单个 DocType 单据的完整字段，可选 fields 只取指定字段",
        "risk_level": "low",
        "schema": {
            "type": "object",
            "properties": {
                "doctype": {"type": "string", "description": "DocType 名，如 Sales Order"},
                "name": {"type": "string", "description": "单据名/主键"},
                "fields": {"type": "array", "items": {"type": "string"}, "description": "可选，只返回这些字段"},
            },
            "required": ["doctype", "name"],
        },
        "execute": get,
    },
    {
        "name": "doc_crud.list",
        "label": "查询单据列表",
        "description": "按条件查询 DocType 单据列表，支持 filters/fields/limit/order_by/start",
        "risk_level": "low",
        "schema": {
            "type": "object",
            "properties": {
                "doctype": {"type": "string", "description": "DocType 名"},
                "filters": {"type": "object", "description": "过滤条件，如 {\"status\": \"Open\"}"},
                "fields": {"type": "array", "items": {"type": "string"}},
                "limit": {"type": "integer"},
                "order_by": {"type": "string"},
                "start": {"type": "integer", "description": "分页偏移"},
            },
            "required": ["doctype"],
        },
        "execute": list,
    },
    {
        "name": "doc_crud.create",
        "label": "新建单据",
        "description": "新建一个 DocType 单据，values 为字段字典",
        "risk_level": "high",
        "schema": {
            "type": "object",
            "properties": {
                "doctype": {"type": "string"},
                "values": {"type": "object"},
            },
            "required": ["doctype", "values"],
        },
        "execute": create,
    },
    {
        "name": "doc_crud.update",
        "label": "更新单据",
        "description": "更新单据字段，values 为要修改的字段字典",
        "risk_level": "high",
        "schema": {
            "type": "object",
            "properties": {
                "doctype": {"type": "string"},
                "name": {"type": "string"},
                "values": {"type": "object"},
            },
            "required": ["doctype", "name", "values"],
        },
        "execute": update,
    },
    {
        "name": "doc_crud.delete",
        "label": "删除单据",
        "description": "删除一个单据",
        "risk_level": "high",
        "schema": {
            "type": "object",
            "properties": {
                "doctype": {"type": "string"},
                "name": {"type": "string"},
            },
            "required": ["doctype", "name"],
        },
        "execute": delete,
    },
    {
        "name": "doc_crud.submit",
        "label": "提交单据",
        "description": "提交（submit）一个单据",
        "risk_level": "high",
        "schema": {
            "type": "object",
            "properties": {
                "doctype": {"type": "string"},
                "name": {"type": "string"},
            },
            "required": ["doctype", "name"],
        },
        "execute": submit,
    },
    {
        "name": "doc_crud.cancel",
        "label": "取消单据",
        "description": "取消（cancel）一个单据",
        "risk_level": "high",
        "schema": {
            "type": "object",
            "properties": {
                "doctype": {"type": "string"},
                "name": {"type": "string"},
            },
            "required": ["doctype", "name"],
        },
        "execute": cancel,
    },
]
