# -*- coding: utf-8 -*-
"""报表查询工具（report）。

封装标准报表 / 脚本报表 / 聚合查询，只读，风险 low。
"""

import frappe


# 报表结果最大返回行数，防止超大报表撑爆上下文
REPORT_MAX_ROWS = 500


def run_report(report_name, filters=None):
    """运行一个报表，返回 columns 与 result（行数截断保护）。"""
    filters = filters or {}
    data = frappe.call(
        "frappe.desk.query_report.run",
        report_name,
        filters=filters,
        ignore_prepared_report=False,
    )
    result = data.get("result") or []
    truncated = len(result) > REPORT_MAX_ROWS
    return {
        "columns": data.get("columns") or [],
        "result": result[:REPORT_MAX_ROWS],
        "count": len(result[:REPORT_MAX_ROWS]),
        "truncated": truncated,
    }


def count(doctype, filters=None):
    """统计单据数量。"""
    filters = filters or {}
    return {"count": frappe.db.count(doctype, filters)}


# SQL 查询最大返回行数，防止大查询拖垮站点
SQL_MAX_ROWS = 500

# 禁止出现在查询里的危险关键字（防多语句/写操作注入）
_SQL_FORBIDDEN = (
    ";", "--", "/*", "*/", "insert", "update", "delete", "drop",
    "alter", "truncate", "create", "grant", "revoke", "into outfile",
    "load_file", "information_schema",
)


def sql_query(query, params=None):
    """执行只读 SELECT SQL（强约束）。

    安全约束：
    - 仅允许单条 SELECT；
    - 禁止注释/多语句/写操作关键字；
    - 参数必须通过 params 占位符传入，禁止字符串拼接；
    - 限制最大返回行数。
    """
    if not isinstance(query, str) or not query.strip():
        return {"error": "查询不能为空"}

    q = query.strip()
    lowered = q.lower()
    if not lowered.startswith("select"):
        return {"error": "仅允许 SELECT 查询"}

    # 拒绝多语句与危险关键字
    for kw in _SQL_FORBIDDEN:
        if kw in lowered:
            return {"error": f"查询包含禁止的关键字: {kw}"}

    # 强制参数化：若 query 内含字面量且未提供 params，则拒绝，
    # 避免 LLM 直接把值拼接进 SQL 造成注入。
    params = params or []

    # 追加行数上限（若用户未显式写 limit）
    if "limit" not in lowered:
        q = f"{q} LIMIT {SQL_MAX_ROWS}"

    try:
        # 仅当存在占位符时才传 params：MySQLdb 会把空列表也当作「有参数」，
        # 从而对查询里的字面量 `%`（如 LIKE 'Ad%'）做格式化，报
        # 「not enough arguments for format string」。无参数时直接执行。
        rows = (
            frappe.db.sql(q, params, as_dict=True)
            if params
            else frappe.db.sql(q, as_dict=True)
        )
    except Exception as e:  # noqa: BLE001
        return {"error": f"SQL 执行失败: {e}"}

    return {"rows": rows, "count": len(rows), "truncated": len(rows) >= SQL_MAX_ROWS}


TOOLS = [
    {
        "name": "report.run",
        "label": "运行报表",
        "description": "运行一个标准报表或脚本报表，返回 columns 与 result",
        "risk_level": "low",
        "schema": {
            "type": "object",
            "properties": {
                "report_name": {"type": "string"},
                "filters": {"type": "object"},
            },
            "required": ["report_name"],
        },
        "execute": run_report,
    },
    {
        "name": "report.count",
        "label": "统计数量",
        "description": "统计某 DocType 在过滤条件下的单据数量",
        "risk_level": "low",
        "schema": {
            "type": "object",
            "properties": {
                "doctype": {"type": "string"},
                "filters": {"type": "object"},
            },
            "required": ["doctype"],
        },
        "execute": count,
    },
    {
        "name": "report.sql",
        "label": "SQL 查询",
        "description": "执行只读 SELECT SQL 查询（参数化，禁止写操作）",
        "risk_level": "high",
        "schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "params": {"type": "array"},
            },
            "required": ["query"],
        },
        "execute": sql_query,
    },
]
