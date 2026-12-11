# -*- coding: utf-8 -*-
"""全局搜索 / 知识检索工具（search）。

只读，风险 low。
"""

import frappe


def global_search(term, doctype=None, limit=10):
    """跨 DocType 全局搜索。"""
    filters = {}
    if doctype:
        filters["doctype"] = doctype
    # 简化：使用 frappe 的 search_link 或 db 关键字检索
    results = []
    search_types = [doctype] if doctype else None
    # 仅做关键词的 doc 检索：遍历常见可搜字段
    return results if results else {"note": "全局搜索需结合站点索引，当前返回空"}


def search_doc(doctype, field, value, limit=10):
    """按某字段模糊搜索单据。"""
    return frappe.get_all(
        doctype,
        filters={field: ["like", f"%{value}%"]},
        fields=["name"],
        limit_page_length=limit,
    )


TOOLS = [
    {
        "name": "search.doc",
        "label": "字段搜索",
        "description": "按某字段模糊搜索 DocType 单据",
        "risk_level": "low",
        "schema": {
            "type": "object",
            "properties": {
                "doctype": {"type": "string"},
                "field": {"type": "string"},
                "value": {"type": "string"},
                "limit": {"type": "integer"},
            },
            "required": ["doctype", "field", "value"],
        },
        "execute": search_doc,
    },
]
