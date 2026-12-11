# -*- coding: utf-8 -*-
"""erpnext-ai 智能体全量自动化测试。

运行方式（需先安装 app 并完成建站/演示数据初始化）：

    bench --site <site> run-tests --app erpnext_ai

覆盖：
  1) 工具注册表完整性（28 个内置工具、名字清洗、白名单）；
  2) 只读工具实际执行；
  3) 安全模型（高危审批 / 白名单 / 敏感 DocType 黑名单 / SQL 注入防护）；
  4) doc_crud 增删改查闭环；
  5) 规划器任务树；
  6) 长期记忆；
  7) API 层各端点（会话 / 任务 / 日志 / 配置 / 记忆 / 数字人）；
  8) 高危工具审批流（approve 重放执行）；
  9) 智能体执行循环（非流式 + 流式，真实 LLM，需配置 api_key，否则自动跳过）。
"""

import frappe
from frappe.tests import IntegrationTestCase

from erpnext_ai.core import planner
from erpnext_ai.core import memory as memory_service
from erpnext_ai.core import tool_registry
from erpnext_ai.core.tool_registry import ApprovalRequired, ToolNotAllowed
from erpnext_ai.core.agent_loop import AgentRunner
from erpnext_ai.tools.doc_crud import _guard_doctype
from erpnext_ai.tools.report import sql_query
from erpnext_ai.api import agent as agent_api
from erpnext_ai.api import config as config_api
from erpnext_ai.api import conversation as conv_api
from erpnext_ai.api import digital_human as dh_api
from erpnext_ai.api import log as log_api
from erpnext_ai.api import memory as memory_api
from erpnext_ai.api import task as task_api


# ---------------------------------------------------------------------------
# 辅助函数
# ---------------------------------------------------------------------------
def _cleanup_conversation(conv):
    """删除会话及其关联任务/消息/日志，并提交（绕过 Link 校验，供测试清理）。

    会话管理接口（archive/rename）与审批/执行循环会通过 `frappe.db.set_value` /
    `db_update` 提交事务，故清理也需显式 commit，否则会被 IntegrationTestCase
    的 teardown rollback 撤销，导致测试数据残留。
    """
    if not conv:
        return
    frappe.db.delete("AI Task", {"conversation": conv})
    frappe.db.delete("AI Message", {"conversation": conv})
    frappe.db.delete("AI Run Log", {"conversation": conv})
    frappe.db.delete("AI Conversation", {"name": conv})
    frappe.db.commit()


def _fresh_conversation(title="自动测试会话"):
    r = conv_api.create(title=title)
    if not r.get("ok"):
        raise RuntimeError(f"创建会话失败: {r}")
    return r["data"]["conversation_id"]


def _execute(tool, args, whitelist=None, auto_approve=False):
    return tool_registry.execute_tool(tool, args, whitelist=whitelist,
                                      auto_approve=auto_approve)


def _has_llm_key():
    try:
        return bool(frappe.get_doc("AI Agent Profile", "default").get_password("api_key"))
    except Exception:  # noqa: BLE001
        return False


# ---------------------------------------------------------------------------
# 1. 工具注册表
# ---------------------------------------------------------------------------
class TestToolRegistry(IntegrationTestCase):
    def test_all_tools_registered(self):
        self.assertEqual(len(tool_registry.all_tools()), 28)

    def test_tool_names_unique(self):
        names = [t["name"] for t in tool_registry.all_tools()]
        self.assertEqual(len(names), len(set(names)))

    def test_tool_structure_complete(self):
        for t in tool_registry.all_tools():
            self.assertTrue(t.get("name"), "工具缺少 name")
            self.assertTrue(t.get("description"), f"{t.get('name')} 缺少 description")
            self.assertIsInstance(t.get("schema"), dict, f"{t.get('name')} schema 非法")
            self.assertEqual(t.get("schema", {}).get("type"), "object",
                             f"{t.get('name')} schema.type != object")
            self.assertTrue(callable(t.get("execute")), f"{t.get('name')} execute 不可调用")

    def test_risk_levels(self):
        risks = [t.get("risk_level", "low") for t in tool_registry.all_tools()]
        self.assertTrue(all(r in ("low", "high") for r in risks), "存在非法风险等级")
        self.assertEqual(risks.count("high"), 11, "高危工具数量应为 11")
        self.assertEqual(risks.count("low"), 17, "只读工具数量应为 17")

    def test_resolve_tool(self):
        for t in tool_registry.all_tools():
            name = t["name"]
            self.assertIsNotNone(tool_registry.resolve_tool(name), f"无法解析 {name}")
            self.assertIsNotNone(
                tool_registry.resolve_tool(tool_registry._sanitize_fn_name(name)),
                f"无法解析下划线名 {name}",
            )

    def test_get_tool_schemas_sanitized(self):
        schemas = tool_registry.get_tool_schemas()
        self.assertEqual(len(schemas), 28)
        for s in schemas:
            self.assertNotIn(".", s["function"]["name"],
                             f"function.name 未清洗: {s['function']['name']}")

    def test_whitelist_filter(self):
        schemas = tool_registry.get_tool_schemas(whitelist=["system.whoami", "doc_crud.get"])
        self.assertEqual(len(schemas), 2)
        self.assertEqual(
            {s["function"]["name"] for s in schemas},
            {"system_whoami", "doc_crud_get"},
        )


# ---------------------------------------------------------------------------
# 2. 只读工具执行
# ---------------------------------------------------------------------------
class TestReadonlyTools(IntegrationTestCase):
    def test_system_tools(self):
        r = _execute("system.whoami", {})
        self.assertIn("user", r)
        self.assertIn("roles", r)

        r = _execute("system.site_info", {})
        self.assertIn("version", r)

        r = _execute("system.list_doctypes", {"limit": 3})
        self.assertIsInstance(r, list)
        self.assertEqual(len(r), 3)

        r = _execute("system.get_doctype_schema", {"doctype": "Customer"})
        self.assertIn("fields", r)
        self.assertGreater(r.get("field_count", 0), 0)

        r = _execute("system.list_modules", {})
        self.assertIsInstance(r, list)
        self.assertGreater(len(r), 0)

    def test_doc_crud_read(self):
        r = _execute("doc_crud.list", {"doctype": "User", "limit": 3, "fields": ["name", "email"]})
        self.assertIsInstance(r, list)
        self.assertGreater(len(r), 0)

        r = _execute("doc_crud.get", {"doctype": "User", "name": "Administrator", "fields": ["name"]})
        self.assertEqual(r.get("name"), "Administrator")

    def test_search_tools(self):
        r = _execute("search.doc", {"doctype": "User", "field": "email", "value": "@", "limit": 3})
        self.assertIsInstance(r, list)

        r = _execute("search.global", {"term": "Administrator", "doctype": "User", "limit": 5})
        self.assertIn("results", r)

    def test_report_count(self):
        r = _execute("report.count", {"doctype": "User"})
        self.assertIn("count", r)
        self.assertGreater(r["count"], 0)

    def test_production_readonly(self):
        self.assertIsInstance(_execute("production_plan.list", {}), list)
        self.assertIsInstance(_execute("production_plan.workstation_capacity", {}), list)
        self.assertIsInstance(_execute("production_plan.list_work_orders", {"limit": 3}), list)

    def test_integration_readonly(self):
        self.assertIsInstance(_execute("integration.list_endpoints", {}), list)


# ---------------------------------------------------------------------------
# 3. 安全模型
# ---------------------------------------------------------------------------
class TestSecurity(IntegrationTestCase):
    def test_high_risk_requires_approval(self):
        with self.assertRaises(ApprovalRequired):
            _execute("doc_crud.create",
                     {"doctype": "ToDo", "values": {"description": "x"}},
                     auto_approve=False)

    def test_auto_approve_bypass(self):
        r = _execute("doc_crud.create",
                     {"doctype": "ToDo", "values": {"description": "安全测试", "status": "Open"}},
                     auto_approve=True)
        self.assertIn("name", r)
        _execute("doc_crud.delete", {"doctype": "ToDo", "name": r["name"]}, auto_approve=True)

    def test_whitelist_rejection(self):
        with self.assertRaises(ToolNotAllowed):
            _execute("doc_crud.list", {"doctype": "User"}, whitelist=["system.whoami"])

    def test_unknown_tool_rejected(self):
        with self.assertRaises(ToolNotAllowed):
            _execute("hack.inject", {}, auto_approve=True)

    def test_forbidden_doctype_write(self):
        for dt in ("User", "Role", "System Settings", "Installed Application", "DocType"):
            with self.assertRaises(frappe.PermissionError, msg=f"{dt} 写操作应被拦截"):
                _guard_doctype(dt, write=True)

    def test_forbidden_doctype_read_allowed(self):
        # 读操作不拦截
        self.assertEqual(_guard_doctype("User", write=False), "User")

    def test_sql_injection_guards(self):
        r = sql_query("select * from tabUser; drop table tabUser")
        self.assertIn("禁止的关键字", r.get("error", ""))

        r = sql_query("delete from tabUser")
        self.assertIn("仅允许 SELECT", r.get("error", ""))

        r = sql_query("select name from tabUser limit 1; -- 注释")
        self.assertIn("禁止的关键字", r.get("error", ""))

    def test_sql_legal_select(self):
        r = sql_query("select name from tabUser where name like 'Ad%'")
        self.assertIn("rows", r)
        self.assertGreater(len(r["rows"]), 0)


# ---------------------------------------------------------------------------
# 4. doc_crud 增删改查闭环
# ---------------------------------------------------------------------------
class TestDocCrudCycle(IntegrationTestCase):
    def test_crud_cycle(self):
        r = _execute("doc_crud.create",
                     {"doctype": "ToDo", "values": {"description": "CRUD 闭环测试", "status": "Open"}},
                     auto_approve=True)
        name = r["name"]
        self.assertTrue(name)

        r = _execute("doc_crud.get", {"doctype": "ToDo", "name": name})
        self.assertEqual(r.get("name"), name)

        _execute("doc_crud.update", {"doctype": "ToDo", "name": name, "values": {"description": "已更新"}},
                 auto_approve=True)
        r = _execute("doc_crud.get", {"doctype": "ToDo", "name": name})
        self.assertEqual(r.get("description"), "已更新")

        r = _execute("doc_crud.delete", {"doctype": "ToDo", "name": name}, auto_approve=True)
        self.assertEqual(r.get("deleted"), name)
        self.assertFalse(frappe.db.exists("ToDo", name))


# ---------------------------------------------------------------------------
# 5. 规划器任务树
# ---------------------------------------------------------------------------
class TestPlanner(IntegrationTestCase):
    def test_task_tree(self):
        conv = _fresh_conversation()
        self.addCleanup(_cleanup_conversation, conv)

        roots = planner.build_plan(conv, [
            {"title": "根任务A", "children": [{"title": "子任务A1"}, {"title": "子任务A2"}]},
            {"title": "根任务B"},
        ])
        self.assertEqual(len(roots), 2)

        tree = planner.get_task_tree(conv)
        self.assertEqual(len(tree), 2)
        root_a = next(t for t in tree if t["title"] == "根任务A")
        self.assertEqual(len(root_a["children"]), 2)


# ---------------------------------------------------------------------------
# 6. 长期记忆
# ---------------------------------------------------------------------------
class TestMemory(IntegrationTestCase):
    def test_memory_crud(self):
        name = memory_service.save_memory("default", "用户偏好：报告用中文",
                                          kind="preference", user="Administrator", importance=0.9)
        self.assertTrue(name)

        got = memory_service.retrieve_memory("default", user="Administrator", limit=10)
        self.assertTrue(any(m["name"] == name for m in got))

        got = memory_service.retrieve_memory("default", user="Administrator", query="中文", limit=10)
        self.assertTrue(any(m["name"] == name for m in got))

        listed = memory_service.list_memory(limit=50)
        self.assertTrue(any(m["name"] == name for m in listed))

        self.assertTrue(memory_service.delete_memory(name))
        self.assertFalse(frappe.db.exists("AI Memory", name))


# ---------------------------------------------------------------------------
# 7. API 层
# ---------------------------------------------------------------------------
class TestConversationApi(IntegrationTestCase):
    def test_conversation_lifecycle(self):
        conv = _fresh_conversation()
        self.addCleanup(_cleanup_conversation, conv)

        r = conv_api.list(status="active")
        self.assertTrue(r["ok"])
        self.assertTrue(any(c["conversation_id"] == conv for c in r["data"]["conversations"]))

        r = conv_api.rename(conversation_id=conv, title="重命名后")
        self.assertTrue(r["ok"])
        self.assertEqual(r["data"]["title"], "重命名后")

        r = conv_api.archive(conversation_id=conv)
        self.assertEqual(r["data"]["status"], "archived")

        r = conv_api.list(status="archived")
        self.assertTrue(any(c["conversation_id"] == conv for c in r["data"]["conversations"]))

        r = conv_api.unarchive(conversation_id=conv)
        self.assertEqual(r["data"]["status"], "active")

        r = conv_api.history(conversation_id=conv)
        self.assertTrue(r["ok"])
        self.assertIn("messages", r["data"])

    def test_conversation_not_found(self):
        r = conv_api.history(conversation_id="NOT-EXIST")
        self.assertFalse(r["ok"])
        self.assertEqual(r["error"]["code"], "CONV_NOT_FOUND")


class TestConfigApi(IntegrationTestCase):
    def test_config_endpoints(self):
        r = config_api.get(agent_profile="default")
        self.assertTrue(r["ok"])
        self.assertEqual(r["data"]["agent_profile"], "default")

        r = config_api.tools()
        self.assertTrue(r["ok"])
        self.assertEqual(len(r["data"]["tools"]), 28)

        r = dh_api.config()
        self.assertTrue(r["ok"])
        self.assertIn("tts_enabled", r["data"])


class TestMemoryApi(IntegrationTestCase):
    def test_memory_endpoints(self):
        r = memory_api.list(limit=5)
        self.assertTrue(r["ok"])
        self.assertIn("memories", r["data"])

        r = memory_api.delete(memory_id="NOT-EXIST")
        self.assertFalse(r["ok"])
        self.assertEqual(r["error"]["code"], "MEM_NOT_FOUND")


class TestAgentApiValidation(IntegrationTestCase):
    def test_agent_run_validation(self):
        r = agent_api.run(conversation_id=None, message="x")
        self.assertFalse(r["ok"])
        self.assertEqual(r["error"]["code"], "CONV_NOT_FOUND")

        conv = _fresh_conversation()
        self.addCleanup(_cleanup_conversation, conv)
        r = agent_api.run(conversation_id=conv, message="")
        self.assertFalse(r["ok"])
        self.assertEqual(r["error"]["code"], "INVALID")

    def test_agent_approve_validation(self):
        r = agent_api.approve(task_id="NOT-EXIST", approved=True)
        self.assertFalse(r["ok"])
        self.assertEqual(r["error"]["code"], "TASK_NOT_FOUND")


class TestTaskLogApi(IntegrationTestCase):
    def test_task_tree_endpoint(self):
        conv = _fresh_conversation()
        self.addCleanup(_cleanup_conversation, conv)

        r = task_api.tree(conversation_id=conv)
        self.assertTrue(r["ok"])
        self.assertIn("tasks", r["data"])

        r = task_api.get(task_id="NOT-EXIST")
        self.assertFalse(r["ok"])
        self.assertEqual(r["error"]["code"], "TASK_NOT_FOUND")

        r = log_api.list(conversation_id=conv)
        self.assertTrue(r["ok"])
        self.assertIn("logs", r["data"])


# ---------------------------------------------------------------------------
# 8. 高危工具审批流
# ---------------------------------------------------------------------------
class TestApprovalFlow(IntegrationTestCase):
    def test_approve_replays_pending_tool(self):
        conv = _fresh_conversation()
        self.addCleanup(_cleanup_conversation, conv)

        task = planner.create_task(conv, "待审批高危工具", status="running")
        task.mark_pending_approval("system.whoami", {})
        frappe.db.commit()

        r = agent_api.approve(task_id=task.name, approved=True)
        self.assertTrue(r["ok"])
        self.assertTrue(r["data"]["executed"]["ok"])

        task.reload()
        self.assertEqual(task.status, "done")

    def test_approve_reject_skips(self):
        conv = _fresh_conversation()
        self.addCleanup(_cleanup_conversation, conv)

        task = planner.create_task(conv, "拒绝审批任务", status="running")
        task.mark_pending_approval("system.whoami", {})
        frappe.db.commit()

        r = agent_api.approve(task_id=task.name, approved=False)
        self.assertTrue(r["ok"])
        self.assertIsNone(r["data"]["executed"])


# ---------------------------------------------------------------------------
# 9. 智能体执行循环（真实 LLM，需 api_key）
# ---------------------------------------------------------------------------
class TestAgentLoopLLM(IntegrationTestCase):
    def test_non_stream_loop(self):
        if not _has_llm_key():
            self.skipTest("未配置 AI Agent Profile api_key，跳过 LLM 端到端测试")

        conv = _fresh_conversation()
        self.addCleanup(_cleanup_conversation, conv)

        result = AgentRunner(conv).run("请调用 system.whoami 工具，告诉我当前登录用户是谁")
        self.assertIsNone(result.get("error"), f"LLM 执行出错: {result.get('error')}")

        has_reply = bool((result.get("reply") or "").strip())
        has_tool = bool(result.get("tool_calls"))
        self.assertTrue(has_reply or has_tool, "既无答复也无工具调用")

        # 消息持久化
        roles = [m["role"] for m in frappe.get_all(
            "AI Message", filters={"conversation": conv}, fields=["role"])]
        self.assertIn("user", roles)
        self.assertIn("assistant", roles)

        # 运行日志持久化
        events = [l["event"] for l in frappe.get_all(
            "AI Run Log", filters={"conversation": conv}, fields=["event"])]
        self.assertIn("llm_call", events)

    def test_stream_loop(self):
        if not _has_llm_key():
            self.skipTest("未配置 AI Agent Profile api_key，跳过 LLM 端到端测试")

        conv = _fresh_conversation()
        self.addCleanup(_cleanup_conversation, conv)

        events = []
        for event, _data in AgentRunner(conv).run_stream("请用一句话介绍 ERPNext"):
            events.append(event)

        self.assertIn("done", events)
        self.assertNotIn("error", events)
