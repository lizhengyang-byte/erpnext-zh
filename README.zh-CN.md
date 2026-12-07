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

本仓库相对上游的差异如下：

| 文件 | 说明 |
| --- | --- |
| `erpnext/locale/zh.po` | 简体中文语言包，13,415 条词条全部译出（原为 10,963 条，覆盖率 82.6%；另补入 `main.pot` 独有词条 139 条） |
| `erpnext/locale/zh_TW.po` | 繁体中文语言包，同规模补齐（2,306 条未译 + 139 条 pot 独有，以简体译文经台湾正体用语转换） |
| `README.zh-CN.md` | 本中文说明 |

- 词条顺序、msgid、msgctxt、占位符（`{0}`、`{1}`、`%(name)s`、`%s`、`%d`）与上游一一对应，`msgfmt` 可正常编译；新增块零格式错误。
- 术语沿用社区既有译法：Sales Order=销售订单、Purchase Order=采购订单、Item=物料、Stock Entry=物料移动、Delivery Note=销售出库、Journal Entry=日记账凭证、Payment Entry=收付款凭证、Work Order=生产工单、BOM=物料清单、Valuation Rate=成本价、Stock Reconciliation=库存调账、Repost Item Valuation=物料成本价追溯调整等。

## 国产化改造

面向国内市场的本地化适配，改动集中在集成层与区域化层，核心业务逻辑不动。

**已移除（依赖境外服务、国内不可用）**

- Plaid 银行账户聚合：删除 `erpnext/erpnext_integrations/doctype/plaid_settings` 整个 DocType；同步清理 `Bank` 上的 `plaid_access_token` 字段、前端「Refresh Plaid Link」入口、工作台入口、`hooks.py` 中每小时同步任务，并把两条历史迁移（v12_0、v16_0）置为空操作，避免旧站点升级报错。银行对账改用本仓库自带的银行流水导入（Excel/CSV/MT940）。
- YouTube 视频子系统：删除 `Video`、`Video Settings` 两个 DocType、`YouTube Interactions` 报表、`hooks.py` 中的每小时同步任务，以及 `BOM`、`Item` 列表页跳 YouTube 的帮助视频入口；v13_0 迁移置空。
- 非中国区域化实现：删除 `erpnext/regional/` 下的 Australia、Italy、South Africa、Turkey、United Arab Emirates、United States 六个包，以及依附于它们的 DocType 与报表（`Import Supplier Invoice`、`UAE VAT Settings`/`UAE VAT Account`、`South Africa VAT Settings`/`South Africa VAT Account`、`Electronic Invoice Register`、`IRS 1099`、`UAE VAT 201`、`VAT Audit Report`、`IRS 1099 Form` 打印格式）；`hooks.py` 中对应的 `doc_events`（Italy 销项/贷项发票与地址州代码、UAE 采购发票校验）与 `Company after_rename`、`regional_overrides` 全部清空；11 条相关历史迁移置为空操作。
- 非中国地址模板：删除 Bosnia、Croatia、Denmark、Germany、Luxembourg、Sweden、Switzerland、Taiwan、United States 共 9 个模板，仅保留 `china.html`。

**保留未动（附理由）**

- 其他国家科目表 JSON：纯数据文件，保留不加载即无影响，删除会牵连所属目录测试。
- `telephony`（Twilio/Exotel）、`edi`：删除会牵连 Call Log、Communication 与 hooks 事件，风险高于收益，暂留。
- `Lower Deduction Certificate`：已与通用预提税逻辑（`Tax Withholding Entry` 字段与取数）深度耦合，单独删除需改通用代码，暂留（默认不启用）。

**已新增（中国区域化，由 Frappe 区域化钩子自动接入，无需改核心代码）**

| 文件 | 作用 |
| --- | --- |
| `erpnext/regional/china/setup.py` | 新建公司时创建增值税发票字段；安装向导选中国时建立销项/进项税率模板 |
| `erpnext/regional/address_template/templates/china.html` | 中文地址格式（省—市—区—详细地址—邮编） |
| `erpnext/accounts/doctype/account/chart_of_accounts/verified/cn_china_chart_of_accounts.json` | 企业会计准则科目表，122 个科目，带科目编码、6 大会计要素分组、往来/银行/固定资产/累计折旧/存货等 account_type |

**增值税发票要素（自定义字段）**

- 销售发票：发票类型（专票/普票/电子普票/数电发票）、发票代码、购买方与销售方纳税人识别号
- 采购发票：发票类型、发票代码、销售方与购买方纳税人识别号

**增值税税率模板**

- 销项：13% / 9% / 6% / 0%（13% 默认）
- 进项：13% / 9% / 6% / 3%（简易计税）/ 0%（13% 默认）
- 记账科目取自科目表「应交税费—应交增值税—销项税额/进项税额」

**启用步骤**

1. 安装向导选国家「China」、本位币「CNY」、语言「简体中文」；
2. 建账时财务模板选「China - 企业会计准则科目表（含科目编码）」；
3. 税率变动时在「销售/采购税费及收费模板」中按需改税率即可，不改代码。

**验证与已知限制**

- 已做静态校验：改动 Python 文件编译通过、改动 JSON 结构合法、全仓库无 Plaid 残留引用、科目表 122 个科目编码唯一且顶层 6 要素分组正确、`bank.js` 花括号配平。
- 清理后复验：全仓 3155 个 Python 文件语法通过，1345 个 JSON 可解析，YouTube/境外区域化/上述 DocType 名称残留引用为 0。
- 未在真实 `bench` 环境跑通安装（本机无 Frappe/MariaDB），因此 `create_custom_fields`、税费模板写入等运行时行为需在正式站点首次建账后核对一次。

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
