# -*- coding: utf-8 -*-
"""OpenAI 兼容大模型客户端。

统一走 Chat Completions 协议（POST {base_url}/chat/completions），
天然兼容 OpenAI / DeepSeek / Moonshot / 通义 / vLLM / Ollama 等。
支持 function calling（tools + tool_choice）与流式（stream）。
"""

import json

import frappe
import requests

# 超时与重试配置（秒）
DEFAULT_TIMEOUT = 60
MAX_RETRIES = 3


class LLMError(Exception):
    """大模型调用失败。"""


class LLMClient:
    """封装一次对话补全请求：重试、超时、token 统计、流式回调。"""

    def __init__(self, profile):
        """profile: AI Agent Profile 文档或 dict。"""
        if isinstance(profile, dict):
            self.base_url = (profile.get("base_url") or "").rstrip("/")
            self.api_key = profile.get("api_key")
            self.model = profile.get("model")
            self.temperature = profile.get("temperature", 0.2)
            self.max_tokens = profile.get("max_tokens", 4096)
        else:
            self.base_url = (profile.base_url or "").rstrip("/")
            self.api_key = profile.get_password("api_key")
            self.model = profile.model
            self.temperature = profile.temperature or 0.2
            self.max_tokens = profile.max_tokens or 4096

    # ------------------------------------------------------------------
    @property
    def endpoint(self):
        """补全端点。兼容 base_url 已含 /v1 或直接指向 /v1。"""
        base = self.base_url.rstrip("/")
        if base.endswith("/chat/completions"):
            return base
        if base.endswith("/v1"):
            return base + "/chat/completions"
        return base + "/chat/completions"

    def _headers(self):
        return {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }

    # ------------------------------------------------------------------
    def chat(self, messages, tools=None, stream=False, on_token=None):
        """发起一次对话补全，返回 (reply_dict, usage)。

        messages: OpenAI 格式消息列表。
        tools: function calling 工具 schema 列表（可选）。
        stream: 是否流式；流式时 on_token(text) 逐段回调。
        """
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        if stream:
            return self._chat_stream(payload, on_token)

        return self._chat_once(payload)

    def _chat_once(self, payload):
        """非流式，带重试。"""
        last_err = None
        for attempt in range(MAX_RETRIES):
            try:
                resp = requests.post(
                    self.endpoint,
                    headers=self._headers(),
                    data=json.dumps(payload),
                    timeout=DEFAULT_TIMEOUT,
                )
                if resp.status_code >= 400:
                    raise LLMError(
                        f"LLM HTTP {resp.status_code}: {resp.text[:500]}"
                    )
                data = resp.json()
                return self._extract(data)
            except LLMError as e:
                last_err = e
                break  # 4xx/5xx 不重试
            except requests.RequestException as e:
                last_err = e
                if attempt == MAX_RETRIES - 1:
                    break
        raise LLMError(f"LLM 调用失败: {last_err}")

    def _chat_stream(self, payload, on_token):
        """流式（SSE），边收边回调 on_token。"""
        # 必须在请求体里显式声明 stream=true，否则 provider 返回非流式 JSON，
        # iter_lines 读不到 "data:" 行导致内容为空（真机测试暴露）。
        payload = dict(payload)
        payload["stream"] = True
        resp = requests.post(
            self.endpoint,
            headers=self._headers(),
            data=json.dumps(payload),
            timeout=DEFAULT_TIMEOUT,
            stream=True,
        )
        if resp.status_code >= 400:
            raise LLMError(f"LLM HTTP {resp.status_code}: {resp.text[:500]}")

        content_parts = []
        tool_calls = {}
        # 用 decode_unicode=False 拿原始字节，再手动按 UTF-8 解码，避免 requests
        # 对 text/event-stream（无 charset）误判为 Latin-1 导致中文乱码。
        for raw in resp.iter_lines(decode_unicode=False):
            line = raw.decode("utf-8") if raw else ""
            if not line or not line.startswith("data:"):
                continue
            chunk = line[len("data:"):].strip()
            if chunk == "[DONE]":
                break
            try:
                obj = json.loads(chunk)
            except json.JSONDecodeError:
                continue
            delta = (obj.get("choices") or [{}])[0].get("delta", {})
            # 文本增量
            text = delta.get("content")
            if text:
                content_parts.append(text)
                if on_token:
                    on_token(text)
            # 工具调用增量
            for tc in delta.get("tool_calls") or []:
                idx = tc.get("index", 0)
                slot = tool_calls.setdefault(
                    idx,
                    {"id": None, "type": "function", "function": {"name": "", "arguments": ""}},
                )
                if tc.get("id"):
                    slot["id"] = tc["id"]
                fn = tc.get("function") or {}
                # name 通常只在首个分片出现，用「仅空时赋值」防重复拼接
                if fn.get("name") and not slot["function"]["name"]:
                    slot["function"]["name"] = fn["name"]
                elif fn.get("name") and slot["function"]["name"] != fn["name"]:
                    # 某些 provider 会把 name 分片重复发送，取第一次完整值
                    slot["function"]["name"] = fn["name"]
                if fn.get("arguments"):
                    slot["function"]["arguments"] += fn["arguments"]

        reply = {"content": "".join(content_parts) or None}
        if tool_calls:
            reply["tool_calls"] = [tool_calls[i] for i in sorted(tool_calls)]
        return reply, {}

    def _extract(self, data):
        """从非流式响应提取 content 与 tool_calls。"""
        choice = (data.get("choices") or [{}])[0]
        msg = choice.get("message", {})
        reply = {"content": msg.get("content")}
        tcs = msg.get("tool_calls")
        if tcs:
            reply["tool_calls"] = tcs
        usage = data.get("usage") or {}
        return reply, usage
