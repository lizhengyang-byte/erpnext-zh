# -*- coding: utf-8 -*-
"""AI Run Log DocType 服务层。"""
import frappe
from frappe.model.document import Document


class AIRunLog(Document):
    """运行日志：记录每步 llm_call / tool_call / tool_result / error / plan。"""

    def before_insert(self):
        if not self.created_at:
            self.created_at = frappe.utils.now()
