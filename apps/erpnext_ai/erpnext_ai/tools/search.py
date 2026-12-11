# -*- coding: utf-8 -*-
"""全局搜索 / 知识检索工具（search）。

只读，风险 low。
"""

import frappe

# 全局搜索最大遍历的 DocType 数（避免遍历全部 DocType 拖慢请求）
_MAX_SCAN_DOCTYPES = 150


def _searchable_doctypes():
    """返回优先可搜索的业务 DocType：有 title_field 或 search_fields 的非 Single/子表。"""
    all_dt = frappe.get_all(
        "DocType",
        filters={"issingle": 0, "istable": 0},
        fields=["name", "title_field", "search_fields"],
        limit_page_length=100000,
    )
    scored = []
    for d in all_dt:
        title = d.get("title_field") or ""
        search = d.get("search_fields") or ""
        score = (1 if title else 0) + (1 if search else 0)
        scored.append((score, d["name"], title))
    scored.sort(key=lambda x: -x[0])
    return scored[:_MAX_SCAN_DOCTYPES]


def global_search(term, doctype=None, limit=10):
    """跨 DocType 全局搜索：按名称或标题字段模糊匹配。

    - 指定 doctype：只搜该类型（快）。
    - 未指定：遍历有 title_field / search_fields 的业务 DocType。
    """
    if not term or not str(term).strip():
        return {"error": "搜索词不能为空"}
    term = str(term).strip()
    limit = min(int(limit) or 10, 50)

    if doctype:
        targets = [(0, doctype, None)]
    else:
        targets = _searchable_doctypes()

    results = []
    for _score, dt, _pre_title in targets:
        try:
            meta = frappe.get_meta(dt)
        except Exception:  # noqa: BLE001
            continue
        title = (getattr(meta, "title_field", None) or "name") or "name"
        fields = ["name"]
        or_filters = [{"name": ["like", f"%{term}%"]}]
        if title and title != "name":
            fields.append(title)
            or_filters.append({title: ["like", f"%{term}%"]})
        try:
            rows = frappe.get_all(
                dt,
                or_filters=or_filters,
                fields=fields,
                limit_page_length=5,
                order_by="modified desc",
            )
        except Exception:  # noqa: BLE001
            continue
        for r in rows:
            title_val = r.get(title) if title != "name" else r.get("name")
            results.append(
                {
                    "doctype": dt,
                    "name": r.get("name"),
                    "title": title_val or r.get("name"),
                }
            )
        if len(results) >= limit:
            break

    results = results[:limit]
    return {"results": results, "count": len(results)}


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
        "name": "search.global",
        "label": "全局搜索",
        "description": "跨 DocType 按名称/标题模糊搜索单据，返回匹配的 doctype 与名称",
        "risk_level": "low",
        "schema": {
            "type": "object",
            "properties": {
                "term": {"type": "string", "description": "搜索关键词"},
                "doctype": {"type": "string", "description": "可选，限定某个 DocType"},
                "limit": {"type": "integer"},
            },
            "required": ["term"],
        },
        "execute": global_search,
    },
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
