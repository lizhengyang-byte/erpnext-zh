# -*- coding: utf-8 -*-
"""AI Agent Profile DocType 服务层。"""
import frappe
from frappe.model.document import Document


class AIAgentProfile(Document):
    """智能体配置：大模型接入参数 + 系统提示词 + 工具白名单。"""

    def validate(self):
        """校验：base_url / model / api_key 至少给出可用的接入配置。"""
        if not self.model:
            frappe.throw("模型名不能为空")
        if not self.base_url:
            frappe.throw("Base URL 不能为空")


@frappe.whitelist()
def has_permission(doc, ptype, user):
    """权限判断：AI Agent Profile 仅系统管理员可管理。"""
    if frappe.session.user == "Administrator":
        return True
    return "System Manager" in frappe.get_roles(user)
