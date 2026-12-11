# -*- coding: utf-8 -*-
"""AI Conversation DocType 服务层。"""
import frappe
from frappe.model.document import Document


class AIConversation(Document):
    """会话：关联智能体配置与用户，承载一轮或多轮对话。"""

    def before_insert(self):
        """自动补审计时间。"""
        now = frappe.utils.now()
        if not self.created_at:
            self.created_at = now
        if not self.updated_at:
            self.updated_at = now

    def touch(self):
        """刷新更新时间。"""
        self.updated_at = frappe.utils.now()
        self.db_update()
