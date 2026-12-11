# -*- coding: utf-8 -*-
"""智能体运行循环（Agent Loop）。

理解 -> 规划 -> 执行 -> 汇报 -> 记忆。
本阶段实现非流式闭环：组装上下文、调用 LLM、处理 tool_calls、回填结果、
写日志、返回结构化结果。
"""

import json
import time

import frappe

from erpnext_ai.core.llm_client import LLMClient, LLMError
from erpnext_ai.core import memory as memory_service
from erpnext_ai.core import planner as planner_service
from erpnext_ai.core import tool_registry

# 单轮最多循环次数（防死循环）
MAX_LOOP = 8


class AgentRunner:
    """一次对话执行。"""

    def __init__(self, conversation_id):
        self.conversation_id = conversation_id
        self.conversation = frappe.get_doc("AI Conversation", conversation_id)
        self.profile = frappe.get_doc("AI Agent Profile", self.conversation.agent_profile)
        self.llm = LLMClient(self.profile)
        self.whitelist = self._load_whitelist()
        self.tool_calls_log = []  # 本次执行的所有 tool_call（用于返回）
        self.step = 0

    # ------------------------------------------------------------------
    def _load_whitelist(self):
        """从配置读取工具白名单（名称集合）。空=全部。"""
        names = []
        for row in self.profile.get("tool_whitelist") or []:
            if row.get("tool_name"):
                names.append(row["tool_name"])
        return names or None

    # ------------------------------------------------------------------
    def _log(self, event, payload, latency_ms=0, task=None):
        """写一条 ai_run_log。"""
        self.step += 1
        # payload 是 JSON 字段；工具结果里可能含 datetime/date 等不可 JSON 化的
        # 对象（如 list_work_orders 返回的 planned_start_date），先序列化成
        # 字符串再落库，否则 Frappe 校验报「Object of type datetime is not
        # JSON serializable」（真机测试暴露）。
        if payload is not None and not isinstance(payload, str):
            payload = json.dumps(payload, ensure_ascii=False, default=str)
        frappe.get_doc(
            {
                "doctype": "AI Run Log",
                "conversation": self.conversation_id,
                "task": task,
                "step": self.step,
                "event": event,
                "payload": payload,
                "latency_ms": latency_ms,
            }
        ).insert(ignore_permissions=True)

    def _save_message(self, role, content, tool_calls=None, tool_call_id=None,
                      tokens_in=0, tokens_out=0):
        """写一条 ai_message。

        tool_calls 字段是 JSON（存字符串），而 LLM 回的是 list[dict]，这里先
        序列化成 JSON 字符串再落库，否则 Frappe 校验报「cannot be a list」。
        """
        if tool_calls is not None and not isinstance(tool_calls, str):
            tool_calls = json.dumps(tool_calls, ensure_ascii=False, default=str)
        doc = frappe.get_doc(
            {
                "doctype": "AI Message",
                "conversation": self.conversation_id,
                "role": role,
                "content": content,
                "tool_calls": tool_calls,
                "tool_call_id": tool_call_id,
                "tokens_in": tokens_in,
                "tokens_out": tokens_out,
            }
        )
        doc.insert(ignore_permissions=True)
        return doc

    # ------------------------------------------------------------------
    def _load_history(self, limit=20):
        """加载会话历史（最近 N 条，按时间正序），转成 OpenAI 消息格式。

        注意：先按 creation desc 取最近 N 条，再反转成正序，
        避免 limit_page_length 截取到「最早」的 N 条导致历史失真。
        """
        msgs = frappe.get_all(
            "AI Message",
            filters={"conversation": self.conversation_id},
            fields=["role", "content", "tool_calls", "tool_call_id", "name"],
            order_by="creation desc",
            limit_page_length=limit,
        )
        msgs = list(reversed(msgs))
        out = []
        for m in msgs:
            if m["role"] == "user":
                out.append({"role": "user", "content": m["content"]})
            elif m["role"] == "assistant":
                item = {"role": "assistant", "content": m["content"] or ""}
                if m["tool_calls"]:
                    try:
                        item["tool_calls"] = json.loads(m["tool_calls"])
                    except (TypeError, ValueError):
                        item["tool_calls"] = m["tool_calls"]
                out.append(item)
            elif m["role"] == "tool":
                out.append(
                    {
                        "role": "tool",
                        "tool_call_id": m["tool_call_id"],
                        "content": m["content"],
                    }
                )
            # system 角色不重复注入，system_prompt 单独处理
        return out

    def _build_messages(self, user_message):
        """组装完整消息列表：system_prompt + 记忆 + 历史 + 当前用户消息。"""
        system = self.profile.system_prompt or "你是一个 ERP 智能助手。"
        # 注入长期记忆（若启用）
        if self.profile.memory_enabled:
            mems = memory_service.retrieve_memory(
                self.profile.name, user=self.conversation.user, limit=5
            )
            if mems:
                lines = ["", "## 已记忆的信息"]
                for mm in mems:
                    lines.append(f"- [{mm['kind']}] {mm['content']}")
                system += "\n".join(lines)

        messages = [{"role": "system", "content": system}]
        messages.extend(self._load_history())
        messages.append({"role": "user", "content": user_message})
        return messages

    # ------------------------------------------------------------------
    def run(self, user_message):
        """执行一轮对话，返回结构化结果 dict。"""
        start = time.time()

        # 1. 保存用户消息
        self._save_message("user", user_message)

        # 2. 组装上下文
        messages = self._build_messages(user_message)
        tools = tool_registry.get_tool_schemas(self.whitelist)

        # 3. 循环：LLM -> tool_call -> 执行 -> 回填
        reply_text = None
        tasks = []
        for _ in range(MAX_LOOP):
            t0 = time.time()
            try:
                reply, usage = self.llm.chat(messages, tools=tools)
            except LLMError as e:
                self._log("error", {"message": str(e)})
                return self._error("LLM_ERROR", str(e))
            latency = int((time.time() - t0) * 1000)
            self._log(
                "llm_call",
                {"usage": usage, "has_tool_calls": bool(reply.get("tool_calls"))},
                latency_ms=latency,
            )

            tool_calls = reply.get("tool_calls")
            if not tool_calls:
                # 无工具调用：视为最终答复
                reply_text = reply.get("content") or ""
                self._save_message(
                    "assistant",
                    reply_text,
                    tokens_in=usage.get("prompt_tokens", 0),
                    tokens_out=usage.get("completion_tokens", 0),
                )
                break

            # 有工具调用
            self._save_message(
                "assistant",
                reply.get("content"),
                tool_calls=tool_calls,
                tokens_in=usage.get("prompt_tokens", 0),
                tokens_out=usage.get("completion_tokens", 0),
            )

            # 把 assistant 的工具调用追加进 messages
            assistant_msg = {"role": "assistant", "content": reply.get("content") or ""}
            assistant_msg["tool_calls"] = tool_calls
            messages.append(assistant_msg)

            # 执行每个工具
            for tc in tool_calls:
                fn = tc["function"]
                name = fn["name"]
                try:
                    args = json.loads(fn.get("arguments") or "{}")
                except ValueError:
                    args = {}
                # 记录任务
                task = planner_service.create_task(
                    self.conversation_id,
                    f"调用工具 {name}",
                    status="running",
                )
                tasks.append({"task_id": task.name, "title": task.title})
                self._log("tool_call", {"tool": name, "args": args}, task=task.name)

                try:
                    result = tool_registry.execute_tool(name, args, self.whitelist)
                    ok = True
                    err_code = None
                except tool_registry.ApprovalRequired as e:
                    result = {"approval_required": True, "reason": str(e)}
                    ok = False
                    err_code = "APPROVAL_REQUIRED"
                    # 记录待审批工具，供 approve 端点重放执行
                    pending_task = frappe.get_doc("AI Task", task.name)
                    pending_task.mark_pending_approval(name, args)
                except tool_registry.ToolNotAllowed as e:
                    result = {"error": str(e)}
                    ok = False
                    err_code = "TOOL_NOT_ALLOWED"
                except Exception as e:  # noqa: BLE001
                    result = {"error": str(e)}
                    ok = False
                    err_code = "TOOL_ERROR"

                self._log(
                    "tool_result" if ok else "error",
                    {"tool": name, "result": result},
                    task=task.name,
                )
                self.tool_calls_log.append(
                    {"tool": name, "args": args, "result": result}
                )

                # 回填 tool 消息
                self._save_message(
                    "tool",
                    json.dumps(result, ensure_ascii=False, default=str),
                    tool_call_id=tc.get("id"),
                )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.get("id"),
                        "content": json.dumps(result, ensure_ascii=False, default=str),
                    }
                )

                if ok:
                    task = frappe.get_doc("AI Task", task.name)
                    task.mark_done(result=json.dumps(result, ensure_ascii=False, default=str))
                elif err_code == "APPROVAL_REQUIRED":
                    # 已由 mark_pending_approval 置为 pending_approval，不覆盖
                    pass
                else:
                    task = frappe.get_doc("AI Task", task.name)
                    task.mark_failed(result=json.dumps(result, ensure_ascii=False, default=str))

        if reply_text is None:
            reply_text = ""

        # 4. 记忆抽取（异步可选，这里简化：仅当启用时直接不抽取，留给后续）
        self.conversation.touch()

        elapsed = int((time.time() - start) * 1000)
        return {
            "message_id": None,  # 由 api 层补最后一条 assistant 消息 id
            "reply": reply_text,
            "tasks": tasks,
            "tool_calls": self.tool_calls_log,
            "latency_ms": elapsed,
        }

    def _error(self, code, message):
        return {
            "message_id": None,
            "reply": "",
            "tasks": [],
            "tool_calls": self.tool_calls_log,
            "error": {"code": code, "message": message},
        }

    # ------------------------------------------------------------------
    # 流式执行：以生成器实现，逐事件 yield (event, data)。
    # 事件对齐契约 §2.2：plan / tool_call / tool_result / token / done / error。
    # ------------------------------------------------------------------
    def run_stream(self, user_message):
        """流式执行一轮对话（生成器）。

        逐事件 yield (event, data) 元组；data 为可 JSON 序列化的 dict。
        结束时 yield ("done", {...})。
        """
        start = time.time()

        # 1. 保存用户消息
        self._save_message("user", user_message)

        # 2. 组装上下文
        messages = self._build_messages(user_message)
        tools = tool_registry.get_tool_schemas(self.whitelist)

        reply_text = None
        tasks = []
        total_usage = {}

        for _ in range(MAX_LOOP):
            t0 = time.time()
            token_parts = []

            def _on_token(text):
                token_parts.append(text)

            try:
                reply, usage = self.llm.chat(
                    messages, tools=tools, stream=True, on_token=_on_token
                )
            except LLMError as e:
                self._log("error", {"message": str(e)})
                yield ("error", {"code": "LLM_ERROR", "message": str(e)})
                return

            # token 逐段推送：LLM 流式回调已把增量收集到 token_parts，
            # 这里按接收顺序逐段 emit，保证前端按序渲染。
            for part in token_parts:
                yield ("token", {"text": part})

            latency = int((time.time() - t0) * 1000)
            if usage:
                total_usage.update(usage)
            self._log(
                "llm_call",
                {"usage": usage, "has_tool_calls": bool(reply.get("tool_calls"))},
                latency_ms=latency,
            )

            tool_calls = reply.get("tool_calls")
            if not tool_calls:
                reply_text = "".join(token_parts) or reply.get("content") or ""
                self._save_message(
                    "assistant",
                    reply_text,
                    tokens_in=usage.get("prompt_tokens", 0),
                    tokens_out=usage.get("completion_tokens", 0),
                )
                break

            self._save_message(
                "assistant",
                reply.get("content"),
                tool_calls=tool_calls,
                tokens_in=usage.get("prompt_tokens", 0),
                tokens_out=usage.get("completion_tokens", 0),
            )

            assistant_msg = {"role": "assistant", "content": reply.get("content") or ""}
            assistant_msg["tool_calls"] = tool_calls
            messages.append(assistant_msg)

            plan_tasks = [
                {"title": f"调用工具 {tc['function']['name']}"} for tc in tool_calls
            ]
            yield ("plan", {"tasks": plan_tasks})

            for tc in tool_calls:
                fn = tc["function"]
                name = fn["name"]
                try:
                    args = json.loads(fn.get("arguments") or "{}")
                except ValueError:
                    args = {}

                task = planner_service.create_task(
                    self.conversation_id, f"调用工具 {name}", status="running"
                )
                tasks.append({"task_id": task.name, "title": task.title})
                self._log("tool_call", {"tool": name, "args": args}, task=task.name)
                yield ("tool_call", {"task_id": task.name, "tool": name, "args": args})

                try:
                    result = tool_registry.execute_tool(name, args, self.whitelist)
                    ok = True
                    err_code = None
                except tool_registry.ApprovalRequired as e:
                    result = {"approval_required": True, "reason": str(e)}
                    ok = False
                    err_code = "APPROVAL_REQUIRED"
                    pending_task = frappe.get_doc("AI Task", task.name)
                    pending_task.mark_pending_approval(name, args)
                    yield (
                        "approval_required",
                        {"task_id": task.name, "tool": name, "reason": str(e)},
                    )
                except tool_registry.ToolNotAllowed as e:
                    result = {"error": str(e)}
                    ok = False
                    err_code = "TOOL_NOT_ALLOWED"
                except Exception as e:  # noqa: BLE001
                    result = {"error": str(e)}
                    ok = False
                    err_code = "TOOL_ERROR"

                self._log(
                    "tool_result" if ok else "error",
                    {"tool": name, "result": result},
                    task=task.name,
                )
                self.tool_calls_log.append({"tool": name, "args": args, "result": result})
                yield ("tool_result", {"task_id": task.name, "tool": name, "result": result})

                self._save_message(
                    "tool",
                    json.dumps(result, ensure_ascii=False, default=str),
                    tool_call_id=tc.get("id"),
                )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.get("id"),
                        "content": json.dumps(result, ensure_ascii=False, default=str),
                    }
                )

                task = frappe.get_doc("AI Task", task.name)
                if ok:
                    task.mark_done(result=json.dumps(result, ensure_ascii=False, default=str))
                elif err_code == "APPROVAL_REQUIRED":
                    pass
                else:
                    task.mark_failed(result=json.dumps(result, ensure_ascii=False, default=str))

        if reply_text is None:
            reply_text = ""

        self.conversation.touch()
        elapsed = int((time.time() - start) * 1000)

        last = frappe.db.get_value(
            "AI Message",
            {"conversation": self.conversation_id, "role": "assistant"},
            "name",
            order_by="creation desc",
        )
        yield ("done", {"message_id": last, "usage": total_usage, "latency_ms": elapsed})
