# ERPNext 中文版（汉化）

> 本文档为 [frappe/erpnext](https://github.com/frappe/erpnext) 的中文说明，并配套完整简体中文语言包。
> **本项目只翻译语言包与文档，未改动任何源代码。**

## 项目说明

ERPNext 是一套 100% 开源的 ERP 系统，用于支撑企业日常经营。

### 设计初衷

经营企业是件复杂的事——开票、存货、人员、日常事务。市面上这些功能往往分散在多套收费软件里，ERPNext 则把这些全部囊括，且免费。

### 核心功能

- **会计**：现金流管理工具集于一处，从录凭证到汇总分析财务报表。
- **订单管理**：跟踪库存水平、补货，管理销售订单、客户、供应商、发运、交付与订单履约。
- **生产制造**：简化生产周期，跟踪物料消耗，支持产能规划、委外加工等。
- **资产管理**：从采购到处置，从 IT 基础设施到设备，覆盖组织各分支，集中于一套系统。
- **项目**：内部与外部项目均按工期、预算、盈利交付；按项目跟踪任务、工时表与问题。

### 技术底座

- [**Frappe Framework**](https://github.com/frappe/frappe)：Python + JavaScript 编写的全栈 Web 应用框架，提供数据库抽象层、用户认证、REST API 等基础能力。
- [**Frappe UI**](https://github.com/frappe/frappe-ui)：基于 Vue 的 UI 组件库，用于在 Frappe Framework 之上构建单页应用。

## 汉化说明

本仓库相对上游的差异仅有三处：

| 文件 | 说明 |
| --- | --- |
| `erpnext/locale/zh.po` | 简体中文语言包，13,415 条词条全部译出（原为 10,963 条，覆盖率 82.6%；另补入 `main.pot` 独有词条 139 条） |
| `erpnext/locale/zh_TW.po` | 繁体中文语言包，同规模补齐（2,306 条未译 + 139 条 pot 独有，以简体译文经台湾正体用语转换） |
| `README.zh-CN.md` | 本中文说明 |

- 仅修改 `.po` 翻译文件，未触碰任何 Python / JavaScript / JSON 源代码。
- 词条顺序、msgid、msgctxt、占位符（`{0}`、`{1}`、`%(name)s`、`%s`、`%d`）与上游一一对应，`msgfmt` 可正常编译；新增块零格式错误。
- 术语沿用社区既有译法：Sales Order=销售订单、Purchase Order=采购订单、Item=物料、Stock Entry=物料移动、Delivery Note=销售出库、Journal Entry=日记账凭证、Payment Entry=收付款凭证、Work Order=生产工单、BOM=物料清单、Valuation Rate=成本价、Stock Reconciliation=库存调账、Repost Item Valuation=物料成本价追溯调整等。

### 启用方式

系统设置中把语言切换为「简体中文」即可，或直接使用本仓库的 `zh.po` 覆盖上游同名文件后执行：

```bash
bench --site <site> clear-cache
```

## 安装部署

沿用上游方式安装：

```bash
bench get-app https://github.com/lizhengyang-byte/erpnext-zh
bench --site <site> install-app erpnext
```

生产环境部署参见上游文档：<https://docs.frappe.io/erpnext/>

## 相关链接

- 上游仓库：<https://github.com/frappe/erpnext>
- 在线演示：<https://erpnext-demo.frappe.cloud>
- 官方文档：<https://docs.frappe.io/erpnext/>

## 许可证

沿用上游 GPL-3.0 许可证。
