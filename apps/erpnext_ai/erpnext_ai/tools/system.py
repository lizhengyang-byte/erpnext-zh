# -*- coding: utf-8 -*-
"""系统信息工具（system）。

查询站点信息、当前用户、角色权限等，只读，风险 low。
"""

import frappe


def whoami():
    """当前登录用户与角色。"""
    user = frappe.session.user
    return {
        "user": user,
        "roles": frappe.get_roles(user),
        "full_name": frappe.db.get_value("User", user, "full_name"),
    }


def list_doctypes(module=None, limit=50):
    """列出 DocType。"""
    filters = {}
    if module:
        filters["module"] = module
    return frappe.get_all(
        "DocType",
        filters=filters,
        fields=["name", "module"],
        limit_page_length=limit,
        order_by="name asc",
    )


def site_info():
    """站点信息。"""
    return {
        "site": frappe.local.site,
        "version": frappe.__version__,
        "timezone": frappe.db.get_system_setting("time_zone"),
    }


def get_doctype_schema(doctype):
    """读取某 DocType 的字段结构，让智能体了解可查询/可写入的字段。"""
    if not doctype or not isinstance(doctype, str):
        return {"error": "doctype 不能为空"}
    meta = frappe.get_meta(doctype)
    fields = []
    for f in meta.fields:
        fields.append(
            {
                "fieldname": f.fieldname,
                "fieldtype": f.fieldtype,
                "label": f.label or "",
                "reqd": bool(f.reqd),
                "options": f.options or "",
                "istable": bool(getattr(f, "istable", False)),
            }
        )
    return {
        "doctype": doctype,
        "module": meta.module or "",
        "title_field": meta.title_field or "name",
        "is_single": bool(meta.issingle),
        "field_count": len(fields),
        "fields": fields,
    }


def list_modules():
    """列出 ERPNext 的模块清单及各模块 DocType 数量（按数量降序）。"""
    from collections import Counter

    rows = frappe.get_all(
        "DocType",
        fields=["module"],
        limit_page_length=100000,
    )
    counts = Counter(r["module"] for r in rows if r.get("module"))
    return [
        {"module": m, "doctype_count": c}
        for m, c in sorted(counts.items(), key=lambda x: -x[1])
    ]


TOOLS = [
    {
        "name": "system.whoami",
        "label": "当前用户",
        "description": "查询当前登录用户及其角色权限",
        "risk_level": "low",
        "schema": {"type": "object", "properties": {}},
        "execute": whoami,
    },
    {
        "name": "system.list_doctypes",
        "label": "列出 DocType",
        "description": "列出系统中的 DocType（可按模块过滤）",
        "risk_level": "low",
        "schema": {
            "type": "object",
            "properties": {
                "module": {"type": "string"},
                "limit": {"type": "integer"},
            },
        },
        "execute": list_doctypes,
    },
    {
        "name": "system.site_info",
        "label": "站点信息",
        "description": "查询站点名、版本、时区",
        "risk_level": "low",
        "schema": {"type": "object", "properties": {}},
        "execute": site_info,
    },
    {
        "name": "system.get_doctype_schema",
        "label": "DocType 字段结构",
        "description": "读取某 DocType 的字段清单（字段名/类型/标签/必填），让智能体了解可查询的字段",
        "risk_level": "low",
        "schema": {
            "type": "object",
            "properties": {
                "doctype": {"type": "string", "description": "DocType 名"},
            },
            "required": ["doctype"],
        },
        "execute": get_doctype_schema,
    },
    {
        "name": "system.list_modules",
        "label": "列出模块",
        "description": "列出 ERPNext 的模块清单及各模块 DocType 数量",
        "risk_level": "low",
        "schema": {"type": "object", "properties": {}},
        "execute": list_modules,
    },
]
