# -*- coding: utf-8 -*-
"""外部系统对接工具（integration）。

调用管理员预配置的「AI Integration Endpoint」端点（白名单制）：
智能体只能选择已配置的端点名，不能任意指定 URL，从源头控制 SSRF。
可选 HMAC-SHA256 签名（X-Signature 头），密钥用 Frappe Password 字段加密。
"""

import hashlib
import hmac
import json

import frappe
import requests

# 外部调用超时（秒）与响应体截断上限（字符）
HTTP_TIMEOUT = 30
RESP_MAX_CHARS = 100_000


def _get_endpoint(name):
    """读取已启用的端点，不存在或未启用返回 None。"""
    if not name or not frappe.db.exists("AI Integration Endpoint", name):
        return None
    doc = frappe.get_doc("AI Integration Endpoint", name)
    if not doc.enabled:
        return None
    return doc


def list_endpoints():
    """列出已启用的外部端点（不含密钥）。"""
    return frappe.get_all(
        "AI Integration Endpoint",
        filters={"enabled": 1},
        fields=["name", "url", "description"],
        limit_page_length=100,
    )


def http_call(endpoint, method="GET", path="", json_body=None, headers=None):
    """调用一个白名单端点，返回状态码与响应体。

    - method 限 GET / POST / PUT；
    - path 拼接到端点 Base URL 之后；
    - json_body 作为 JSON 请求体（GET 忽略）；
    - headers 可选，额外请求头（如 {"Authorization": "Bearer ..."}），会与默认头合并；
    - 若端点配置了签名密钥，按 auth_type 附加认证：
        * hmac（默认）：HMAC-SHA256 签名头 X-Signature；
        * bearer：Authorization: Bearer <token>。
    """
    doc = _get_endpoint(endpoint)
    if doc is None:
        return {"error": f"端点不存在或未启用: {endpoint}"}

    method = (method or "GET").upper()
    if method not in ("GET", "POST", "PUT"):
        return {"error": f"不支持的 method: {method}（仅 GET/POST/PUT）"}

    base = (doc.url or "").rstrip("/")
    path = (path or "").lstrip("/")
    url = f"{base}/{path}" if path else base

    body_bytes = b""
    if json_body is not None:
        body_bytes = json.dumps(json_body, ensure_ascii=False).encode("utf-8")

    # 合并默认头 + 自定义头（自定义头优先，便于覆盖 Content-Type / 加 Authorization）
    req_headers = {"Content-Type": "application/json"}
    if headers:
        req_headers.update({str(k): str(v) for k, v in headers.items()})

    token = doc.get_password("auth_token")
    auth_type = (doc.get("auth_type") or "hmac").lower()
    if token:
        if auth_type == "bearer":
            req_headers["Authorization"] = f"Bearer {token}"
        else:  # hmac（默认）
            msg = f"{method}\n{path}\n{body_bytes.decode('utf-8')}".encode("utf-8")
            sig = hmac.new(token.encode("utf-8"), msg, hashlib.sha256).hexdigest()
            req_headers["X-Signature"] = sig

    try:
        resp = requests.request(
            method,
            url,
            headers=req_headers,
            data=body_bytes if json_body is not None else None,
            timeout=HTTP_TIMEOUT,
        )
    except requests.RequestException as e:
        return {"error": f"请求失败: {e}"}

    truncated = len(resp.text) > RESP_MAX_CHARS
    try:
        body = resp.json()
    except ValueError:
        body = {"raw": resp.text[:RESP_MAX_CHARS]}

    return {
        "status_code": resp.status_code,
        "body": body,
        "truncated": truncated,
    }


TOOLS = [
    {
        "name": "integration.list_endpoints",
        "label": "外部端点列表",
        "description": "列出已启用的外部系统端点（白名单）",
        "risk_level": "low",
        "schema": {"type": "object", "properties": {}},
        "execute": list_endpoints,
    },
    {
        "name": "integration.http_call",
        "label": "调用外部系统",
        "description": "调用一个白名单外部端点（GET/POST/PUT），可选 HMAC 签名或 Bearer Token，支持自定义请求头",
        "risk_level": "high",
        "schema": {
            "type": "object",
            "properties": {
                "endpoint": {"type": "string", "description": "端点名（AI Integration Endpoint）"},
                "method": {"type": "string", "enum": ["GET", "POST", "PUT"]},
                "path": {"type": "string", "description": "相对路径，如 /orders"},
                "json_body": {"type": "object", "description": "JSON 请求体"},
                "headers": {"type": "object", "description": "额外请求头，如 {\"Authorization\": \"Bearer x\"}"},
            },
            "required": ["endpoint"],
        },
        "execute": http_call,
    },
]
