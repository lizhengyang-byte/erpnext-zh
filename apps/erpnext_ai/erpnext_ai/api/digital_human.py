# -*- coding: utf-8 -*-
"""数字人 API（digital_human）。

对应契约 §7：config。
"""

import frappe


def _envelope(data=None, error=None):
    if error:
        return {"ok": False, "data": None, "error": error}
    return {"ok": True, "data": data, "error": None}


@frappe.whitelist()
def config():
    """数字人形象/语音配置。本阶段返回默认占位，后续阶段接入。"""
    return _envelope(
        {
            "model_url": "/assets/erpnext_ai/models/default.model3.json",
            "tts_enabled": False,
            "voice": "zh-CN",
        }
    )
