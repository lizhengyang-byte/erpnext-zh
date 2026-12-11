# -*- coding: utf-8 -*-
"""工具注册与调度。

- 内置工具定义在 erpnext_ai.tools 包下，每个工具暴露 name/schema/execute。
- 工具经 AI Tool Registry（ai_tool_registry）做白名单 / 风险 / 审批校验。
- 工具以当前登录用户身份执行，受 Frappe 权限系统约束。
"""

import importlib

import frappe

from erpnext_ai.core.llm_client import LLMError


class ToolNotAllowed(Exception):
    """工具不在白名单或未启用。"""


class ApprovalRequired(Exception):
    """工具需要人工审批。"""


# 内置工具模块映射：工具名前缀 -> 模块
_BUILTIN_MODULES = {
    "doc_crud": "erpnext_ai.tools.doc_crud",
    "report": "erpnext_ai.tools.report",
    "workflow": "erpnext_ai.tools.workflow",
    "search": "erpnext_ai.tools.search",
    "system": "erpnext_ai.tools.system",
    "production": "erpnext_ai.tools.production",
    "integration": "erpnext_ai.tools.integration",
}


def _registry_row(tool_name):
    """从 ai_tool_registry 读取某工具的注册信息（可能不存在）。"""
    name = frappe.db.exists("AI Tool Registry", tool_name)
    if not name:
        return None
    return frappe.get_doc("AI Tool Registry", tool_name)


def all_tools():
    """返回全部内置工具的完整定义（name/label/description/schema/risk）。"""
    result = []
    for prefix, mod_path in _BUILTIN_MODULES.items():
        try:
            mod = importlib.import_module(mod_path)
        except ImportError:
            continue
        for tool in getattr(mod, "TOOLS", []):
            result.append(tool)
    return result


def get_tool_schemas(whitelist=None):
    """生成 OpenAI function calling 所需的 tools schema 列表。

    whitelist: 允许的工具名集合；None 表示全部。
    """
    schemas = []
    for tool in all_tools():
        if whitelist is not None and tool["name"] not in whitelist:
            continue
        schemas.append(
            {
                "type": "function",
                "function": {
                    "name": tool["name"],
                    "description": tool.get("description", ""),
                    "parameters": tool.get("schema", {"type": "object", "properties": {}}),
                },
            }
        )
    return schemas


def resolve_tool(tool_name):
    """按名称定位内置工具定义。"""
    for tool in all_tools():
        if tool["name"] == tool_name:
            return tool
    return None


def execute_tool(tool_name, args, whitelist=None, auto_approve=False):
    """执行一个工具，返回结果 dict。

    流程：定位 -> 白名单校验 -> 风险/审批校验 -> 调用 execute。
    抛 ToolNotAllowed / ApprovalRequired。
    """
    tool = resolve_tool(tool_name)
    if tool is None:
        raise ToolNotAllowed(f"未知工具: {tool_name}")

    # 白名单校验
    if whitelist is not None and tool_name not in whitelist:
        raise ToolNotAllowed(f"工具不在白名单: {tool_name}")

    # 注册表校验（可配置 enabled / requires_approval / risk）
    reg = _registry_row(tool_name)
    if reg is not None:
        if not reg.enabled:
            raise ToolNotAllowed(f"工具已禁用: {tool_name}")
        if reg.requires_approval and not auto_approve:
            raise ApprovalRequired(f"工具需要人工审批: {tool_name}")
        risk = reg.risk_level or "low"
    else:
        risk = tool.get("risk_level", "low")

    # 高危（未注册时按工具定义）需要审批
    if risk == "high" and not auto_approve:
        raise ApprovalRequired(f"高危工具需要人工审批: {tool_name}")

    func = tool.get("execute")
    if func is None:
        raise ToolNotAllowed(f"工具无执行体: {tool_name}")

    args = args or {}
    return func(**args)
