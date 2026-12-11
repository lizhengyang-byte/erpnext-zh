# -*- coding: utf-8 -*-
"""一键完成建站（Setup Wizard）+ 创建演示账号。

背景（见测试报告 P1/P2）：`bench new-site --install-app erpnext` 只安装 app，
不运行 ERPNext Setup Wizard，导致站点无 Company / 财年 / 科目表；且程序化
`setup_complete()` 不置 `Installed Application.is_setup_complete` 标记、不设
公司默认仓库，于是报表报「无财年」、登录被强制跳转到 `/desk/setup-wizard`、
工单因缺默认仓库而无法提交。

本模块把这几步收敛成可重复执行的命令：

    bench --site <site> execute erpnext_ai.setup.complete_setup
    bench --site <site> execute erpnext_ai.setup.create_demo_user

两者均可重复执行（幂等）。
"""

import frappe


def _set_setup_complete():
    """置 Installed Application.is_setup_complete=1（frappe / erpnext 两个 app）。"""
    for app in ("frappe", "erpnext"):
        name = frappe.db.get_value("Installed Application", {"app_name": app}, "name")
        if name:
            frappe.db.set_value("Installed Application", name, "is_setup_complete", 1)


def _set_company_warehouses(company):
    """补齐公司默认仓库（Work Order 提交依赖 default_wip_warehouse 等）。"""
    comp = frappe.get_doc("Company", company)
    abbr = comp.abbr or "TST"
    defaults = {
        "default_wip_warehouse": f"Work In Progress - {abbr}",
        "default_fg_warehouse": f"Finished Goods - {abbr}",
        "default_warehouse": f"Stores - {abbr}",
        "default_in_transit_warehouse": f"Goods In Transit - {abbr}",
    }
    changed = False
    for field, value in defaults.items():
        if not comp.get(field):
            comp.set(field, value)
            changed = True
    if changed:
        comp.save()


def _enable_manufacturing_operations():
    """开启 Manufacturing Settings 的「工序与作业卡」，否则 BOM 无法带工序路由。"""
    if not frappe.db.get_single_value("Manufacturing Settings", "enable_operations_and_job_cards"):
        frappe.db.set_value(
            "Manufacturing Settings", "Manufacturing Settings",
            "enable_operations_and_job_cards", 1,
        )


def _set_default_language(lang="zh"):
    """把站点默认语言设为简体中文（System Settings.language + lang 默认值）。"""
    if not frappe.db.get_single_value("System Settings", "language"):
        frappe.db.set_value("System Settings", "System Settings", "language", lang)
    if frappe.db.get_default("lang") != lang:
        frappe.db.set_default("lang", lang)


def complete_setup(
    company_name="测试公司",
    country="China",
    currency="CNY",
    chart_of_accounts="Standard with Numbers",
    domain="Manufacturing",
):
    """完成 ERPNext 建站：Setup Wizard + 建站标记 + 公司默认仓库。幂等。"""
    # 1. 尚无 Company 时才跑 Setup Wizard（避免重复建公司）
    if frappe.db.count("Company") == 0:
        from erpnext.setup.setup_wizard.setup_wizard import setup_complete
        from frappe.utils import getdate, nowdate

        fy_start = getdate(nowdate()).replace(month=1, day=1)
        fy_end = getdate(nowdate()).replace(month=12, day=31)
        setup_complete(
            frappe._dict(
                {
                    "country": country,
                    "currency": currency,
                    "language": "zh",
                    "company_name": company_name,
                    "company_abbr": "TST",
                    "domain": domain,
                    "chart_of_accounts": chart_of_accounts,
                    "fy_start_date": str(fy_start),
                    "fy_end_date": str(fy_end),
                    "set_default": 1,
                }
            )
        )

    _set_setup_complete()

    _enable_manufacturing_operations()

    _set_default_language("zh")

    company = (
        frappe.db.get_value("Company", {"company_name": company_name}, "name")
        or frappe.defaults.get_global_default("company")
    )
    if company:
        _set_company_warehouses(company)

    frappe.db.commit()
    return {
        "company": company,
        "fiscal_years": frappe.db.count("Fiscal Year"),
        "accounts": frappe.db.count("Account"),
        "is_setup_complete": frappe.is_setup_complete(),
    }


def create_demo_user(
    email="demo@example.com",
    first_name="演示账号",
    password="Demo@1234",
    role="System Manager",
):
    """创建（或重置）拥有全部权限的演示账号。幂等。

    默认账号：demo@example.com / Demo@1234，System Manager 角色（全权限）。
    """
    if frappe.db.exists("User", email):
        user = frappe.get_doc("User", email)
        user.enabled = 1
        user.new_password = password
        user.language = "zh"
        # 确保拥有 System Manager 角色
        if not any(r.role == role for r in (user.get("roles") or [])):
            user.append("roles", {"role": role})
        user.save()
    else:
        user = frappe.get_doc(
            {
                "doctype": "User",
                "email": email,
                "first_name": first_name,
                "new_password": password,
                "language": "zh",
                "send_welcome_email": 0,
                "roles": [{"role": role}],
            }
        )
        user.insert(ignore_permissions=True)

    frappe.db.commit()
    return {"email": email, "password": password, "role": role}


def seed_demo_data():
    """为演示准备一份开箱即用的样例数据（幂等，可重复执行）。

    - 创建 AI Agent Profile「default」（填好火山方舟 Coding 兼容参数，api_key 留空由用户自填）；
    - 把 28 个内置工具同步进 AI Tool Registry，让工具白名单列表页有数据可看。
    """
    from erpnext_ai.core.tool_registry import all_tools

    # 1. 智能体配置
    if not frappe.db.exists("AI Agent Profile", "default"):
        frappe.get_doc(
            {
                "doctype": "AI Agent Profile",
                "name": "default",
                "llm_provider": "DeepSeek",
                "model": "ark-code-latest",
                "base_url": "https://ark.cn-beijing.volces.com/api/coding/v3",
                "api_key": "",
                "temperature": 0.7,
                "max_tokens": 4096,
                "memory_enabled": 1,
                "system_prompt": (
                    "你是 ERPNext 智能助手，通过自然语言帮助用户查询数据、创建单据、"
                    "运行报表、审批工作流。回答简洁准确，涉及高危操作前先说明影响。"
                ),
            }
        ).insert(ignore_permissions=True)

    # 2. 工具注册表（白名单列表页的数据源）
    for tool in all_tools():
        name = tool.get("name")
        if not name or frappe.db.exists("AI Tool Registry", name):
            continue
        risk = tool.get("risk_level", "low")
        frappe.get_doc(
            {
                "doctype": "AI Tool Registry",
                "name": name,
                "label": tool.get("label", name),
                "description": tool.get("description", ""),
                "risk_level": risk,
                "requires_approval": 1 if risk == "high" else 0,
                "enabled": 1,
            }
        ).insert(ignore_permissions=True)

    frappe.db.commit()
    return {
        "agent_profile": frappe.db.exists("AI Agent Profile", "default"),
        "tool_registry_count": frappe.db.count("AI Tool Registry"),
    }
