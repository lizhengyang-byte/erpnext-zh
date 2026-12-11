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
]
