# -*- coding: utf-8 -*-
"""AI Task DocType 服务层。"""
import frappe
from frappe.model.document import Document


class AITask(Document):
    """规划树节点：parent_task 构成树，status 走状态机。"""

    def before_insert(self):
        if not self.created_at:
            self.created_at = frappe.utils.now()

    def mark_done(self, result=None):
        """标记完成。"""
        self.status = "done"
        if result is not None:
            self.result = result
        self.finished_at = frappe.utils.now()
        self.db_update()

    def mark_failed(self, result=None):
        """标记失败。"""
        self.status = "failed"
        if result is not None:
            self.result = result
        self.finished_at = frappe.utils.now()
        self.db_update()

    def mark_pending_approval(self, tool, args):
        """标记为待审批，并记录待执行的高危工具（供 approve 重放）。"""
        self.status = "pending_approval"
        self.pending_tool = {"tool": tool, "args": args}
        self.db_update()
