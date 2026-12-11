# -*- coding: utf-8 -*-
"""AI Message DocType 服务层。"""
import frappe
from frappe.model.document import Document


class AIMessage(Document):
    """消息：会话内一条消息，含角色、内容、工具调用与 token 统计。"""

    def before_insert(self):
        if not self.created_at:
            self.created_at = frappe.utils.now()
