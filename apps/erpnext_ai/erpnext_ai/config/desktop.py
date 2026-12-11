# -*- coding: utf-8 -*-
"""Desk 桌面图标 / 快捷入口。"""
from frappe import _


def get_data():
    """返回 Desk 桌面配置，注册 erpnext-ai 入口。"""
    return [
        {
            "module_name": "Erpnext AI",
            "category": "Modules",
            "label": _("AI 智能体"),
            "color": "blue",
            "icon": "octicon octicon-sparkle-fill",
            "type": "module",
            "link": "List/AI Agent Profile",
        }
    ]
