# -*- coding: utf-8 -*-
"""AI Memory DocType 服务层。"""
import frappe
from frappe.model.document import Document


class AIMemory(Document):
    """长期记忆条目：fact / preference / procedure / event。"""

    def before_insert(self):
        if not self.created_at:
            self.created_at = frappe.utils.now()
