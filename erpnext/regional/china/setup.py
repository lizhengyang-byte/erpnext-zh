# Copyright (c) 2026, erpnext-zh Contributors
# License: GNU General Public License v3. See license.txt

"""中国区域化：增值税发票字段、增值税税率模板。

由 Frappe 的区域化钩子自动调用，无需改动核心代码：
- ``setup``：新建公司时调用，创建中国增值税发票要素字段；
- ``update_regional_tax_settings``：安装向导选择中国时调用，建立增值税率模板。
"""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

VAT_SALES_RATES = (13, 9, 6, 0)
VAT_PURCHASE_RATES = (13, 9, 6, 3, 0)

INVOICE_TYPE_OPTIONS = "\n".join(
	["增值税专用发票", "增值税普通发票", "增值税电子普通发票", "数电发票（全电发票）"]
)


def setup(company=None, patch=True):
	make_china_invoice_fields()


def make_china_invoice_fields():
	"""增值税发票要素：发票类型、发票代码、购销双方纳税人识别号。"""
	create_custom_fields(
		{
			"Sales Invoice": [
				dict(
					fieldname="cn_invoice_section",
					label="中国增值税发票",
					fieldtype="Section Break",
					insert_after="tax_id",
					collapsible=1,
				),
				dict(
					fieldname="cn_invoice_type",
					label="发票类型",
					fieldtype="Select",
					options=INVOICE_TYPE_OPTIONS,
					default="增值税专用发票",
					insert_after="cn_invoice_section",
				),
				dict(
					fieldname="cn_invoice_code",
					label="发票代码",
					fieldtype="Data",
					insert_after="cn_invoice_type",
					description="数电发票（全电发票）无发票代码，可留空。",
				),
				dict(
					fieldname="cn_buyer_tax_id",
					label="购买方纳税人识别号",
					fieldtype="Data",
					fetch_from="customer.tax_id",
					insert_after="cn_invoice_code",
				),
				dict(
					fieldname="cn_seller_tax_id",
					label="销售方纳税人识别号",
					fieldtype="Data",
					fetch_from="company.tax_id",
				),
			],
			"Purchase Invoice": [
				dict(
					fieldname="cn_invoice_section",
					label="中国增值税发票",
					fieldtype="Section Break",
					insert_after="bill_no",
					collapsible=1,
				),
				dict(
					fieldname="cn_invoice_type",
					label="发票类型",
					fieldtype="Select",
					options=INVOICE_TYPE_OPTIONS,
					default="增值税专用发票",
					insert_after="cn_invoice_section",
				),
				dict(
					fieldname="cn_invoice_code",
					label="发票代码",
					fieldtype="Data",
					insert_after="cn_invoice_type",
					description="数电发票（全电发票）无发票代码，可留空。",
				),
				dict(
					fieldname="cn_seller_tax_id",
					label="销售方纳税人识别号",
					fieldtype="Data",
					fetch_from="supplier.tax_id",
					insert_after="cn_invoice_code",
				),
				dict(
					fieldname="cn_buyer_tax_id",
					label="购买方纳税人识别号",
					fieldtype="Data",
					fetch_from="company.tax_id",
				),
			],
		},
		update=True,
	)


def update_regional_tax_settings(country=None, company=None):
	"""按增值税率建立销项/进项税模板（可在「销售/采购税费及收费模板」中继续维护）。"""
	if not company:
		return

	output_account = _find_account(company, "销项税额")
	input_account = _find_account(company, "进项税额")

	created = 0
	if output_account:
		for rate in VAT_SALES_RATES:
			created += _make_template(
				"Sales Taxes and Charges Template",
				company,
				"中国增值税（销项）{0}%".format(rate),
				output_account,
				rate,
				is_default=(rate == 13),
			)
	if input_account:
		for rate in VAT_PURCHASE_RATES:
			created += _make_template(
				"Purchase Taxes and Charges Template",
				company,
				"中国增值税（进项）{0}%".format(rate),
				input_account,
				rate,
				is_default=(rate == 13),
			)

	if not (output_account and input_account):
		frappe.log_error(
			title="中国增值税模板未全部创建",
			message="未找到应交税费—应交增值税下的销项税额/进项税额科目，company={0}".format(company),
		)
	return created


def _find_account(company, account_name):
	return frappe.db.get_value("Account", {"company": company, "account_name": account_name}, "name")


def _make_template(doctype, company, title, account, rate, is_default=False):
	if frappe.db.exists(doctype, {"title": title, "company": company}):
		return 0
	doc = frappe.get_doc(
		{
			"doctype": doctype,
			"company": company,
			"title": title,
			"is_default": 1 if is_default else 0,
			"taxes": [
				{
					"charge_type": "On Net Total",
					"category": "Total",
					"add_deduct_tax": "Add",
					"account_head": account,
					"description": "增值税 {0}%".format(rate),
					"rate": rate,
				}
			],
		}
	)
	doc.insert(ignore_permissions=True)
	return 1
