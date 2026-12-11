# -*- coding: utf-8 -*-
"""AI Integration Endpoint DocType 服务层。"""
import frappe
from frappe.model.document import Document


class AIIntegrationEndpoint(Document):
    """外部系统端点白名单：URL + 可选签名密钥。"""

    def validate(self):
        if self.url and not str(self.url).startswith(("http://", "https://")):
            frappe.throw("Base URL 必须以 http:// 或 https:// 开头")
