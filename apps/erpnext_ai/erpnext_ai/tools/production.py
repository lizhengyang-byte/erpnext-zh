# -*- coding: utf-8 -*-
"""生产排程/排产工具（production_plan）。

封装 ERPNext 制造模块的 Production Plan（物料计划）与 Work Order（工单），
并提供 ERPNext 原生缺失的「工序级自动排程」：
对工单的工序（Work Order Operation）按交期倒排/正排 + 工作站产能约束，
计算并写回 planned_start_time / planned_end_time。

只读工具 risk low；生成工单 / 写回排程 risk high（需人工审批）。
"""

import frappe
from datetime import timedelta

# 排程单次最多处理的工单数（防止一次性排太多拖垮站点）
_SCHEDULE_MAX_WO = 50


def _capacity_of(workstation):
    """取工作中心产能（Job Capacity），缺省 1（至少 1）。"""
    if not workstation:
        return 1
    cap = frappe.db.get_value("Workstation", workstation, "production_capacity")
    return max(int(cap or 1), 1)


# ---------------------------------------------------------------------------
# 只读工具
# ---------------------------------------------------------------------------
def list_production_plans(limit=20, status=None):
    """列出生产计划。"""
    filters = {}
    if status:
        filters["status"] = status
    return frappe.get_all(
        "Production Plan",
        filters=filters,
        fields=[
            "name", "status", "posting_date", "company",
            "total_planned_qty", "total_produced_qty",
        ],
        limit_page_length=min(int(limit or 20), 100),
        order_by="modified desc",
    )


def get_production_plan(name):
    """读取单个生产计划（核心字段 + 待制造清单 po_items）。"""
    doc = frappe.get_doc("Production Plan", name)
    return {
        "name": doc.name,
        "status": doc.status,
        "company": doc.company,
        "posting_date": str(doc.posting_date or ""),
        "total_planned_qty": doc.total_planned_qty,
        "total_produced_qty": doc.total_produced_qty,
        "for_warehouse": doc.for_warehouse,
        "po_items": [
            {
                "item_code": r.get("item_code"),
                "bom_no": r.get("bom_no"),
                "planned_qty": r.get("planned_qty"),
                "produced_qty": r.get("produced_qty"),
                "pending_qty": r.get("pending_qty"),
                "warehouse": r.get("warehouse"),
                "planned_start_date": str(r.get("planned_start_date") or ""),
            }
            for r in (doc.get("po_items") or [])
        ],
    }


def list_work_orders(status=None, limit=20, item=None, due_before=None, docstatus=1):
    """列出工单。默认取已提交（docstatus=1），按交期升序。

    - docstatus=1（默认）已提交；docstatus=0 草稿（`make_work_order` 刚生成的工单是草稿）。
    """
    filters = {"docstatus": docstatus}
    if status:
        filters["status"] = status
    if item:
        filters["production_item"] = item
    if due_before:
        filters["expected_delivery_date"] = ["<=", due_before]
    return frappe.get_all(
        "Work Order",
        filters=filters,
        fields=[
            "name", "production_item", "qty", "status", "docstatus", "bom_no",
            "planned_start_date", "planned_end_date",
            "expected_delivery_date", "company",
        ],
        limit_page_length=min(int(limit or 20), 200),
        order_by="expected_delivery_date asc",
    )


def get_work_order(name):
    """读取单个工单（含工序 operations）。"""
    doc = frappe.get_doc("Work Order", name)
    return {
        "name": doc.name,
        "status": doc.status,
        "production_item": doc.production_item,
        "qty": doc.qty,
        "bom_no": doc.bom_no,
        "company": doc.company,
        "planned_start_date": str(doc.planned_start_date or ""),
        "planned_end_date": str(doc.planned_end_date or ""),
        "expected_delivery_date": str(doc.expected_delivery_date or ""),
        "operations": [
            {
                "operation": r.get("operation"),
                "workstation": r.get("workstation"),
                "time_in_mins": r.get("time_in_mins"),
                "sequence_id": r.get("sequence_id"),
                "planned_start_time": str(r.get("planned_start_time") or ""),
                "planned_end_time": str(r.get("planned_end_time") or ""),
            }
            for r in (doc.get("operations") or [])
        ],
    }


def workstation_capacity():
    """列出工作中心及其产能（Job Capacity）与状态。"""
    return frappe.get_all(
        "Workstation",
        fields=[
            "name", "status", "production_capacity",
            "total_working_hours", "workstation_type",
        ],
        limit_page_length=500,
    )


# ---------------------------------------------------------------------------
# 写工具（high，需审批）
# ---------------------------------------------------------------------------
def make_work_order(production_plan):
    """从生产计划生成工单（高危：会新建 Work Order）。"""
    doc = frappe.get_doc("Production Plan", production_plan)
    doc.check_permission("write")
    doc.make_work_order()
    # ERPNext 的 make_work_order() 不返回工单名（只用 msgprint 提示），
    # 这里按 production_plan 反查，让智能体能拿到（含草稿）工单列表，
    # 避免「生成了却看不到」的断链（见测试报告 P3）。
    # 注：Production Plan Item 无 planned_end_date 字段，交期（expected_delivery_date）
    # 需由智能体/用户在工单上单独维护（见测试报告 P5 的排程锚点说明）。
    work_orders = frappe.get_all(
        "Work Order",
        filters={"production_plan": production_plan},
        fields=["name", "production_item", "qty", "status", "docstatus"],
        order_by="creation desc",
    )
    return {
        "production_plan": production_plan,
        "work_orders": work_orders,
        "work_order_count": len(work_orders),
    }


def schedule(work_orders, start_date=None, mode="backward"):
    """工序级排程：对给定工单集合计算工序计划时间并写回。

    - 工单须已提交（docstatus=1）且未完成；
    - 每道工序时长 = time_in_mins / workstation.production_capacity（至少 1 分钟）；
    - mode=backward：从交期（expected_delivery_date）倒排；
      mode=forward：从 start_date（缺省当前时间）正排；
    - 写回 Work Order Operation 的 planned_start_time / planned_end_time，
      并同步工单 planned_start_date / planned_end_date；
    - 产能冲突（同工作站同时段并行数超 capacity）记录在 conflicts 中报告，
      不自动重排（真正的有限产能 APS 优化后续阶段再做）。
    """
    if isinstance(work_orders, str):
        work_orders = [work_orders]
    work_orders = [w for w in (work_orders or []) if w]
    if not work_orders:
        return {"error": "work_orders 不能为空"}
    if len(work_orders) > _SCHEDULE_MAX_WO:
        return {"error": f"单次最多排程 {_SCHEDULE_MAX_WO} 个工单，当前 {len(work_orders)}"}

    now = frappe.utils.now_datetime()
    if start_date:
        try:
            base = frappe.utils.get_datetime(start_date)
        except Exception:  # noqa: BLE001
            base = now
    else:
        base = now

    orders = []
    for name in work_orders:
        if not frappe.db.exists("Work Order", name):
            continue
        wo = frappe.get_doc("Work Order", name)
        if wo.docstatus != 1:
            continue
        orders.append(wo)

    # 交期早的优先（倒排时先占产能）
    orders.sort(key=lambda w: (w.expected_delivery_date or w.planned_end_date or "9999"))

    occupancy = {}  # workstation -> [(start, end), ...]
    results = []
    conflicts = []

    for wo in orders:
        ops = sorted(wo.get("operations") or [], key=lambda o: o.sequence_id or 0)
        if not ops:
            continue

        due = wo.expected_delivery_date or wo.planned_end_date
        due_dt = frappe.utils.get_datetime(due) if due else base + timedelta(days=7)
        # 交期字段通常是纯日期（Date），get_datetime 会解析成当天 00:00:00；
        # 倒排语义下「当天交付」应锚定当日结束 23:59:59，否则整体偏早一天（见测试报告 P5）。
        if due_dt.hour == 0 and due_dt.minute == 0 and due_dt.second == 0 and due_dt.microsecond == 0:
            due_dt = due_dt.replace(hour=23, minute=59, second=59, microsecond=0)

        # 计算每道工序的时长（分钟，按工作站并行能力折算）
        dur_list = []
        for op in ops:
            mins = float(op.time_in_mins or 0)
            dur = max(mins / _capacity_of(op.workstation), 1.0)
            dur_list.append((op, op.workstation, dur))

        # 计算计划起止
        planned = []  # [(op, ws, start, end)]，按工序正序
        if mode == "forward":
            cursor = base
            for op, ws, dur in dur_list:
                start = cursor
                end = start + timedelta(minutes=dur)
                planned.append((op, ws, start, end))
                cursor = end
        else:  # backward（默认）
            cursor = due_dt
            rev = []
            for op, ws, dur in reversed(dur_list):
                end = cursor
                start = end - timedelta(minutes=dur)
                rev.append((op, ws, start, end))
                cursor = start
            planned = list(reversed(rev))

        # 产能冲突检测（只记录，不重排）
        for op, ws, start, end in planned:
            if not ws:
                continue
            cap = _capacity_of(ws)
            bucket = occupancy.setdefault(ws, [])
            overlap = sum(1 for (s, e) in bucket if start < e and end > s)
            bucket.append((start, end))
            if overlap >= max(cap, 1):
                conflicts.append(
                    {
                        "work_order": wo.name,
                        "workstation": ws,
                        "operation": op.operation,
                        "planned_start_time": str(start),
                        "planned_end_time": str(end),
                        "overlap_count": overlap,
                        "capacity": cap,
                    }
                )

        # 写回工序计划时间（db_set 精准更新，绕过工单完整 validate 避免状态误伤）
        for op, ws, start, end in planned:
            if op.name:
                frappe.db.set_value("Work Order Operation", op.name, {
                    "planned_start_time": start,
                    "planned_end_time": end,
                })

        # 同步工单计划起止
        wo_start = planned[0][2]
        wo_end = planned[-1][3]
        frappe.db.set_value("Work Order", wo.name, {
            "planned_start_date": wo_start,
            "planned_end_date": wo_end,
        })

        results.append(
            {
                "work_order": wo.name,
                "planned_start_date": str(wo_start),
                "planned_end_date": str(wo_end),
                "operations": [
                    {
                        "operation": op.operation,
                        "workstation": ws,
                        "start": str(start),
                        "end": str(end),
                    }
                    for op, ws, start, end in planned
                ],
            }
        )

    return {
        "scheduled": results,
        "scheduled_count": len(results),
        "conflicts": conflicts,
        "conflict_count": len(conflicts),
    }


TOOLS = [
    {
        "name": "production_plan.list",
        "label": "生产计划列表",
        "description": "列出生产计划（Production Plan），可按状态过滤",
        "risk_level": "low",
        "schema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer"},
                "status": {"type": "string", "description": "如 Draft / Submitted / In Process"},
            },
        },
        "execute": list_production_plans,
    },
    {
        "name": "production_plan.get",
        "label": "生产计划详情",
        "description": "读取单个生产计划的待制造清单（po_items）",
        "risk_level": "low",
        "schema": {
            "type": "object",
            "properties": {"name": {"type": "string", "description": "生产计划名"}},
            "required": ["name"],
        },
        "execute": get_production_plan,
    },
    {
        "name": "production_plan.list_work_orders",
        "label": "工单列表",
        "description": "列出工单（Work Order），默认取已提交（docstatus=1），按交期升序；docstatus=0 可查草稿",
        "risk_level": "low",
        "schema": {
            "type": "object",
            "properties": {
                "status": {"type": "string", "description": "工单状态，如 Not Started / In Process / Completed；不传返回全部状态"},
                "limit": {"type": "integer"},
                "item": {"type": "string", "description": "按物料过滤"},
                "due_before": {"type": "string", "description": "交期早于该日期（YYYY-MM-DD）"},
                "docstatus": {"type": "integer", "description": "0=草稿（make_work_order 刚生成），1=已提交（默认 1）"},
            },
        },
        "execute": list_work_orders,
    },
    {
        "name": "production_plan.get_work_order",
        "label": "工单详情",
        "description": "读取单个工单及其工序（operations）",
        "risk_level": "low",
        "schema": {
            "type": "object",
            "properties": {"name": {"type": "string", "description": "工单名"}},
            "required": ["name"],
        },
        "execute": get_work_order,
    },
    {
        "name": "production_plan.workstation_capacity",
        "label": "工作中心产能",
        "description": "列出工作中心及其产能（Job Capacity）与状态",
        "risk_level": "low",
        "schema": {"type": "object", "properties": {}},
        "execute": workstation_capacity,
    },
    {
        "name": "production_plan.make_work_order",
        "label": "生成工单",
        "description": "从生产计划生成工单（高危：新建 Work Order）",
        "risk_level": "high",
        "schema": {
            "type": "object",
            "properties": {"production_plan": {"type": "string", "description": "生产计划名"}},
            "required": ["production_plan"],
        },
        "execute": make_work_order,
    },
    {
        "name": "production_plan.schedule",
        "label": "工序排程",
        "description": "对工单工序做交期倒排/正排 + 工作站产能约束，写回计划时间（高危）",
        "risk_level": "high",
        "schema": {
            "type": "object",
            "properties": {
                "work_orders": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "工单名列表",
                },
                "start_date": {"type": "string", "description": "正排起点（YYYY-MM-DD），倒排忽略"},
                "mode": {"type": "string", "enum": ["backward", "forward"], "description": "backward 倒排（默认）/ forward 正排"},
            },
            "required": ["work_orders"],
        },
        "execute": schedule,
    },
]
